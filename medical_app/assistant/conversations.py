"""一个会话一份上下文；浏览器身份与临时 Socket 连接分离。"""
import hashlib
import json
from uuid import uuid4

from utils.db_config import get_db_connection
from .contracts import AnalysisError

COOKIE = 'medical_assistant_browser'


def encode(value):
    return json.dumps(value, ensure_ascii=False, default=str)


def decode(value, default):
    return json.loads(value) if isinstance(value, str) else (value if value is not None else default)


def browser_owner(token):
    if not isinstance(token, str) or not 32 <= len(token) <= 100:
        raise AnalysisError('SESSION_REQUIRED', '请先打开助手初始化会话', 401)
    return hashlib.sha256(token.encode()).hexdigest()


def ensure_schema():
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute('''CREATE TABLE IF NOT EXISTS assistant_conversations (
            id CHAR(36) PRIMARY KEY, owner CHAR(64) NOT NULL, title VARCHAR(100) NOT NULL,
            analysis_context JSON NOT NULL, created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY idx_assistant_owner(owner,updated_at)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''')
        cur.execute('''CREATE TABLE IF NOT EXISTS assistant_turns (
            id BIGINT AUTO_INCREMENT PRIMARY KEY, conversation_id CHAR(36) NOT NULL,
            request_id VARCHAR(64) NOT NULL, fingerprint CHAR(64) NOT NULL,
            question TEXT NOT NULL, status VARCHAR(16) NOT NULL DEFAULT 'pending',
            response JSON NULL, created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uk_assistant_request(conversation_id,request_id),
            KEY idx_assistant_turns(conversation_id,id),
            FOREIGN KEY(conversation_id) REFERENCES assistant_conversations(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''')
        cur.execute("SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='assistant_turns' AND column_name='reply_to'")
        if not cur.fetchone()[0]:
            cur.execute('ALTER TABLE assistant_turns ADD COLUMN reply_to JSON NULL')
        cur.execute("SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='assistant_turns' AND column_name='entry_context'")
        if not cur.fetchone()[0]:
            cur.execute('ALTER TABLE assistant_turns ADD COLUMN entry_context JSON NULL')
        conn.commit()


class ConversationRepository:
    @staticmethod
    def _find(cur, owner, conversation_id, lock=False):
        cur.execute('SELECT id,title,analysis_context,created_at,updated_at FROM assistant_conversations '
                    'WHERE owner=%s AND id=%s' + (' FOR UPDATE' if lock else ''), (owner, conversation_id))
        row = cur.fetchone()
        if not row:
            raise AnalysisError('CONVERSATION_NOT_FOUND', '会话不存在', 404)
        return {'id': row[0], 'title': row[1], 'context': decode(row[2], {}),
                'createdAt': str(row[3]), 'updatedAt': str(row[4])}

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
        with get_db_connection() as conn, conn.cursor() as cur:
            self._find(cur, owner, conversation_id, lock=True)
            cur.execute('SELECT COUNT(*) FROM assistant_turns WHERE conversation_id=%s', (conversation_id,))
            if cur.fetchone()[0]:
                raise AnalysisError('REQUEST_CONFLICT', '仅能向空会话导入历史', 409)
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

    def list(self, owner):
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute('SELECT id,title,analysis_context,created_at,updated_at FROM assistant_conversations '
                        'WHERE owner=%s ORDER BY updated_at DESC,id LIMIT 100', (owner,))
            return [{'id': r[0], 'title': r[1], 'context': decode(r[2], {}),
                     'createdAt': str(r[3]), 'updatedAt': str(r[4])} for r in cur.fetchall()]

    def get(self, owner, conversation_id):
        with get_db_connection() as conn, conn.cursor() as cur:
            result = self._find(cur, owner, conversation_id)
            cur.execute("SELECT request_id,question,IF(status='pending' AND updated_at<NOW()-INTERVAL 5 MINUTE,'failed',status),response,created_at,reply_to,entry_context FROM "
                        '(SELECT * FROM assistant_turns WHERE conversation_id=%s ORDER BY id DESC LIMIT 100) recent ORDER BY id',
                        (conversation_id,))
            messages = []
            for request_id, question, status, response, created, reply_to, entry_context in cur.fetchall():
                messages.append({'role': 'user', 'content': question, 'requestId': request_id, 'time': str(created), 'status': status, 'replyTo': decode(reply_to, None), 'entryContext': decode(entry_context, None)})
                if response:
                    messages.append({'role': 'assistant', **decode(response, {}), 'requestId': request_id, 'time': str(created)})
            result['messages'] = messages
            return result

    def rename(self, owner, conversation_id, title):
        if not isinstance(title, str) or not title.strip() or len(title) > 100:
            raise AnalysisError('INVALID_ARGUMENT', '标题必须为1—100个字符')
        with get_db_connection() as conn, conn.cursor() as cur:
            self._find(cur, owner, conversation_id, lock=True)
            cur.execute('UPDATE assistant_conversations SET title=%s,updated_at=NOW() WHERE id=%s', (title.strip(), conversation_id))
            conn.commit()

    def delete(self, owner, conversation_id):
        with get_db_connection() as conn, conn.cursor() as cur:
            self._find(cur, owner, conversation_id, lock=True)
            cur.execute('DELETE FROM assistant_conversations WHERE id=%s', (conversation_id,))
            conn.commit()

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
            evidence = decode(row[0], {}).get('evidence', []) if row else []
            index = reference['evidenceIndex']
            if not 0 <= index < len(evidence):
                raise AnalysisError('EVIDENCE_NOT_FOUND', '被追问的卡片不存在', 404)
            return evidence[index]

    def begin(self, owner, conversation_id, request_id, question, reply_to=None, entry_context=None):
        if not isinstance(request_id, str) or not 1 <= len(request_id) <= 64:
            raise AnalysisError('INVALID_ARGUMENT', '请求编号格式错误')
        if not isinstance(question, str) or not question.strip() or len(question) > 4000:
            raise AnalysisError('INVALID_ARGUMENT', '问题须为1—4000个字符')
        if reply_to is not None and entry_context is not None:
            raise AnalysisError('INVALID_ARGUMENT', '新图表与历史卡片不能同时引用')
        request_content = (json.dumps([question, reply_to, entry_context], ensure_ascii=False, sort_keys=True)
                           if entry_context is not None else (question if reply_to is None else
                           json.dumps([question, reply_to], ensure_ascii=False, sort_keys=True)))
        fingerprint = hashlib.sha256(request_content.encode()).hexdigest()
        with get_db_connection() as conn, conn.cursor() as cur:
            conversation = self._find(cur, owner, conversation_id, lock=True)
            cur.execute('SELECT fingerprint,status,response FROM assistant_turns WHERE conversation_id=%s AND request_id=%s',
                        (conversation_id, request_id))
            previous = cur.fetchone()
            if previous:
                if previous[0] != fingerprint:
                    raise AnalysisError('REQUEST_CONFLICT', '同一个请求编号不能用于不同问题', 409)
                if previous[1] == 'complete':
                    return conversation, decode(previous[2], {})
            cur.execute("SELECT COUNT(*) FROM assistant_turns WHERE conversation_id=%s AND status='pending' AND updated_at>NOW()-INTERVAL 5 MINUTE", (conversation_id,))
            if cur.fetchone()[0]:
                raise AnalysisError('CONVERSATION_BUSY', '该会话正在分析，请稍候', 409)
            cur.execute("UPDATE assistant_turns SET status='failed' WHERE conversation_id=%s AND status='pending'", (conversation_id,))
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
            cur.execute("SELECT question FROM assistant_turns WHERE conversation_id=%s AND request_id=%s AND status='pending'", (conversation_id, request_id))
            row = cur.fetchone()
            if not row:
                raise AnalysisError('REQUEST_CONFLICT', '请求已结束或被替换', 409)
            title = row[0][:30] if conversation['title'] == '新对话' else conversation['title']
            cur.execute('UPDATE assistant_conversations SET analysis_context=%s,title=%s,updated_at=NOW() WHERE id=%s',
                        (encode(context), title, conversation_id))
            cur.execute("UPDATE assistant_turns SET status='complete',response=%s,updated_at=NOW() WHERE conversation_id=%s AND request_id=%s",
                        (encode(response), conversation_id, request_id))
            conn.commit()

    def fail(self, conversation_id, request_id):
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute("UPDATE assistant_turns SET status='failed',updated_at=NOW() WHERE conversation_id=%s AND request_id=%s AND status='pending'", (conversation_id, request_id))
            conn.commit()
