"""一个会话一份上下文；浏览器身份与临时 Socket 连接分离。"""
import hashlib
import json
from uuid import uuid4

from .storage import get_db_connection
from .contracts import AnalysisError

from .management import ConversationManagement

COOKIE = 'tcm_assistant_browser'


def encode(value):
    return json.dumps(value, ensure_ascii=False, default=str)


def decode(value, default):
    return json.loads(value) if isinstance(value, str) else (value if value is not None else default)


def browser_owner(token):
    if not isinstance(token, str) or not 32 <= len(token) <= 100:
        raise AnalysisError('SESSION_REQUIRED', '请先打开助手初始化会话', 401)
    # 数据库保存令牌摘要作为浏览器归属标识，避免把原始 Cookie 写入会话表。
    return hashlib.sha256(token.encode()).hexdigest()


class ConversationRepository(ConversationManagement):
    """会话仓储。begin 在锁内核对请求指纹，避免重试重复调用模型。"""
    @staticmethod
    def _find(cur, owner, conversation_id, lock=False):
        # 读取和加锁共用归属条件，知道会话编号也不能跨浏览器访问。
        cur.execute('SELECT id,title,analysis_context,created_at,updated_at,pinned,favorite,pinned_at FROM assistant_conversations '
                    'WHERE owner=%s AND id=%s' + (' FOR UPDATE' if lock else ''), (owner, conversation_id))
        row = cur.fetchone()
        if not row:
            raise AnalysisError('CONVERSATION_NOT_FOUND', '会话不存在', 404)
        return {'id': row[0], 'title': row[1], 'context': decode(row[2], {}),
                'createdAt': str(row[3]), 'updatedAt': str(row[4]), 'pinned':bool(row[5]), 'favorite':bool(row[6]), 'pinnedAt':str(row[7]) if row[7] else None}

    def create(self, owner, context=None):
        conversation_id = str(uuid4())
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute('INSERT INTO assistant_conversations(id,owner,title,analysis_context) VALUES(%s,%s,%s,%s)',
                        (conversation_id, owner, '新对话', encode(context or {})))
            conn.commit()
        return self.get(owner, conversation_id)

    def import_history(self, owner, conversation_id, messages):
        """一次性迁移旧版浏览器聊天记录；不将历史文字当作统计证据。"""
        if not isinstance(messages, list) or len(messages) > 100:
            raise AnalysisError('INVALID_ARGUMENT', '历史记录最多100条')
        for message in messages:
            if not isinstance(message, dict) or message.get('role') not in ('user', 'assistant') or not isinstance(message.get('content'), str) or len(message['content']) > 16000:
                raise AnalysisError('INVALID_ARGUMENT', '历史消息格式错误')
        # 在同一事务内锁定会话并确认它仍为空，防止并发导入两份历史。
        with get_db_connection() as conn, conn.cursor() as cur:
            self._find(cur, owner, conversation_id, lock=True)
            cur.execute('SELECT COUNT(*) FROM assistant_turns WHERE conversation_id=%s', (conversation_id,))
            if cur.fetchone()[0]:
                raise AnalysisError('REQUEST_CONFLICT', '仅能向空会话导入历史', 409)
            # 只把已有提问与其后的回答配对，忽略没有对应提问的孤立回复。
            question = None
            for message in messages:
                if message['role'] == 'user':
                    question = message['content']
                elif question is not None:
                    response = {'type': 'response', 'content': message['content'], 'evidence': [], 'answerMode': 'history'}
                    cur.execute("INSERT INTO assistant_turns(conversation_id,request_id,fingerprint,question,status,response) VALUES(%s,%s,%s,%s,'complete',%s)",
                                (conversation_id, 'legacy-' + uuid4().hex, hashlib.sha256(question.encode()).hexdigest(), question, encode(response)))
                    question = None
            conn.commit()

    def list(self, owner, offset=0, favorite=False):
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute('SELECT id,title,analysis_context,created_at,updated_at,pinned,favorite,pinned_at FROM assistant_conversations '
                        'WHERE owner=%s '+('AND favorite=1 ' if favorite else '')+'ORDER BY pinned DESC,pinned_at DESC,updated_at DESC,id LIMIT 50 OFFSET %s', (owner, offset))
            return [{'id': r[0], 'title': r[1], 'context': decode(r[2], {}),
                     'createdAt': str(r[3]), 'updatedAt': str(r[4]), 'pinned':bool(r[5]),'favorite':bool(r[6]),'pinnedAt':str(r[7]) if r[7] else None} for r in cur.fetchall()]

    def get(self, owner, conversation_id, before=None, limit=40, around=None):
        with get_db_connection() as conn, conn.cursor() as cur:
            result = self._find(cur, owner, conversation_id)
            # 向前翻页时排除当前最早一轮，防止相邻页重复显示同一问答。
            condition = ' AND id<%s' if before is not None else ''
            values = [conversation_id] + ([before] if before is not None else [])
            if around is not None:
                condition = ' AND id<=%s'; values=[conversation_id,around+limit//2]
            cur.execute("SELECT id,request_id,question,IF(status='pending' AND updated_at<NOW()-INTERVAL 5 MINUTE,'failed',status),response,created_at,reply_to,entry_context FROM "
                        '(SELECT * FROM assistant_turns WHERE conversation_id=%s'+condition+' ORDER BY id DESC LIMIT %s) recent ORDER BY id',
                        (*values,limit))
            messages = []
            for turn_id, request_id, question, status, response, created, reply_to, entry_context in cur.fetchall():
                messages.append({'role': 'user', 'content': question, 'requestId': request_id, 'time': str(created), 'status': status, 'turnId':turn_id, 'replyTo': decode(reply_to, None), 'entryContext': decode(entry_context, None)})
                if response:
                    messages.append({'role': 'assistant', **decode(response, {}), 'turnId':turn_id, 'status':status, 'requestId': request_id, 'time': str(created)})
            result['messages'] = messages
            result['oldestTurnId'] = messages[0]['turnId'] if messages else None
            if messages:
                cur.execute('SELECT COUNT(*) FROM assistant_turns WHERE conversation_id=%s AND id<%s',(conversation_id,messages[0]['turnId']))
                result['hasMore'] = cur.fetchone()[0]>0
            else: result['hasMore']=False
            return result

    def rename(self, owner, conversation_id, title):
        self.update(owner,conversation_id,{'title':title})

    def delete(self, owner, conversation_id):
        with get_db_connection() as conn, conn.cursor() as cur:
            self._find(cur, owner, conversation_id, lock=True)
            cur.execute('DELETE FROM assistant_conversations WHERE id=%s', (conversation_id,))
            conn.commit()

    # 按会话、问题编号和卡片序号找回当时展示的统计证据。
    def reference(self, owner, conversation_id, reference):
        if not isinstance(reference, dict) or set(reference) - {'requestId','evidenceIndex','refreshLatest'}:
            raise AnalysisError('INVALID_ARGUMENT', '卡片引用格式不正确')
        if not isinstance(reference.get('requestId'), str) or not isinstance(reference.get('evidenceIndex'), int) or isinstance(reference['evidenceIndex'], bool):
            raise AnalysisError('INVALID_ARGUMENT', '卡片引用格式不正确')
        if not isinstance(reference.get('refreshLatest', False), bool):
            raise AnalysisError('INVALID_ARGUMENT', '更新版本标识格式不正确')
        with get_db_connection() as conn, conn.cursor() as cur:
            self._find(cur, owner, conversation_id)
            cur.execute("SELECT response FROM assistant_turns WHERE conversation_id=%s AND request_id=%s AND status='complete'", (conversation_id, reference['requestId']))
            row = cur.fetchone()
            # 追问的依据从原轮次中取回，客户端只需传入请求编号和证据下标。
            evidence = decode(row[0], {}).get('evidence', []) if row else []
            index = reference['evidenceIndex']
            if not 0 <= index < len(evidence):
                raise AnalysisError('EVIDENCE_NOT_FOUND', '被追问的卡片不存在', 404)
            return evidence[index]

    # 先登记本轮请求，重复提交时区分结果重放、内容冲突和失败重试。
    def begin(self, owner, conversation_id, request_id, question, reply_to=None, entry_context=None):
        if not isinstance(request_id, str) or not 1 <= len(request_id) <= 64:
            raise AnalysisError('INVALID_ARGUMENT', '请求编号格式错误')
        if not isinstance(question, str) or not question.strip() or len(question) > 4000:
            raise AnalysisError('INVALID_ARGUMENT', '问题须为1—4000个字符')
        # 新图表和历史卡片各有独立范围，一次提问只能指定一个来源。
        if reply_to is not None and entry_context is not None:
            raise AnalysisError('INVALID_ARGUMENT', '新图表与历史卡片不能同时引用')
        request_content = (json.dumps([question, reply_to, entry_context], ensure_ascii=False, sort_keys=True)
                           if entry_context is not None else (question if reply_to is None else
                           json.dumps([question, reply_to], ensure_ascii=False, sort_keys=True)))
        # 将问题及引用范围一起计算指纹，同一编号换了图表也会触发冲突。
        fingerprint = hashlib.sha256(request_content.encode()).hexdigest()
        with get_db_connection() as conn, conn.cursor() as cur:
            conversation = self._find(cur, owner, conversation_id, lock=True)
            cur.execute('SELECT fingerprint,status,response FROM assistant_turns WHERE conversation_id=%s AND request_id=%s',
                        (conversation_id, request_id))
            previous = cur.fetchone()
            if previous:
                # 处理用户先点停止、提问后到达的情况，保留已有的取消决定。
                if previous[1]=='cancelled' and previous[0]=='cancelled-before-start':
                    return conversation, {'type':'cancelled','conversationId':conversation_id,'requestId':request_id}
                if previous[0] != fingerprint:
                    raise AnalysisError('REQUEST_CONFLICT', '同一个请求编号不能用于不同问题', 409)
                # 已完成或已取消的请求直接重放结果，避免再次调用在线模型。
                if previous[1] in ('complete','cancelled'):
                    return conversation, decode(previous[2], {'type':'cancelled','conversationId':conversation_id,'requestId':request_id})
            # 对话内的追问依赖上一轮的分析范围，仍有活跃请求时拒绝并行生成。
            cur.execute("SELECT COUNT(*) FROM assistant_turns WHERE conversation_id=%s AND status='pending' AND updated_at>NOW()-INTERVAL 5 MINUTE", (conversation_id,))
            if cur.fetchone()[0]:
                raise AnalysisError('CONVERSATION_BUSY', '该会话正在分析，请稍候', 409)
            cur.execute("UPDATE assistant_turns SET status='failed' WHERE conversation_id=%s AND status='pending'", (conversation_id,))
            # 重试沿用原轮次并清空残留响应，列表中只保留一条提问。
            if previous:
                cur.execute("UPDATE assistant_turns SET status='pending',response=NULL,updated_at=NOW() WHERE conversation_id=%s AND request_id=%s", (conversation_id, request_id))
            else:
                cur.execute('INSERT INTO assistant_turns(conversation_id,request_id,fingerprint,question,reply_to,entry_context) VALUES(%s,%s,%s,%s,%s,%s)',
                            (conversation_id, request_id, fingerprint, question, encode(reply_to) if reply_to is not None else None, encode(entry_context) if entry_context is not None else None))
            conn.commit()
        return conversation, None

    def complete(self, owner, conversation_id, request_id, context, response):
        with get_db_connection() as conn, conn.cursor() as cur:
            conversation = self._find(cur, owner, conversation_id, lock=True)
            # 生成期间用户可能取消请求，提交前必须再次检查轮次状态。
            cur.execute("SELECT question FROM assistant_turns WHERE conversation_id=%s AND request_id=%s AND status='pending'", (conversation_id, request_id))
            row = cur.fetchone()
            if not row:
                raise AnalysisError('REQUEST_CONFLICT', '请求已结束或被替换', 409)
            title = row[0][:30] if conversation['title'] == '新对话' else conversation['title']
            # 同一事务更新分析范围和最终回答，追问不会读到只更新一半的记录。
            cur.execute('UPDATE assistant_conversations SET analysis_context=%s,title=%s,updated_at=NOW() WHERE id=%s',
                        (encode(context), title, conversation_id))
            cur.execute("UPDATE assistant_turns SET status='complete',response=%s,updated_at=NOW() WHERE conversation_id=%s AND request_id=%s",
                        (encode(response), conversation_id, request_id))
            conn.commit()

    def fail(self, conversation_id, request_id):
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute("UPDATE assistant_turns SET status='failed',updated_at=NOW() WHERE conversation_id=%s AND request_id=%s AND status='pending'", (conversation_id, request_id))
            conn.commit()
