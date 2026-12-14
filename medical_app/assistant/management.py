"""会话列表、全文搜索和生命周期操作；不参与统计或模型调用。"""
from .storage import get_db_connection
from .contracts import AnalysisError

class ConversationManagement:
    # 由会话仓储提供归属校验，所有修改都限定在当前浏览器的会话内。
    def update(self, owner, cid, payload):
        # 只允许修改列表展示字段，分析范围由对话完成流程单独维护。
        if not payload or set(payload)-{'title','pinned','favorite'}: raise AnalysisError('INVALID_ARGUMENT','不支持的会话属性')
        for key in ('pinned','favorite'):
            if key in payload and not isinstance(payload[key],bool): raise AnalysisError('INVALID_ARGUMENT','状态必须为布尔值')
        if 'title' in payload and (not isinstance(payload['title'],str) or not payload['title'].strip() or len(payload['title'])>100): raise AnalysisError('INVALID_ARGUMENT','标题必须为1—100个字符')
        with get_db_connection() as conn,conn.cursor() as cur:
            self._find(cur,owner,cid,lock=True)
            for key,value in payload.items():
                cur.execute('UPDATE assistant_conversations SET '+key+'=%s'+(',pinned_at=IF(%s,NOW(6),NULL)' if key=='pinned' else '')+' WHERE id=%s', (value,value,cid) if key=='pinned' else (value.strip() if key=='title' else value,cid))
            conn.commit()
        return self.get(owner,cid)

    def search(self,owner,query):
        if not isinstance(query,str) or not 1<=len(query.strip())<=100: raise AnalysisError('INVALID_ARGUMENT','搜索词须为1—100个字符')
        # 搜索词按普通文本匹配，先处理转义符本身，再处理两个通配符。
        term=query.strip(); pattern='%'+term.replace('!','!!').replace('%','!%').replace('_','!_')+'%'
        with get_db_connection() as conn,conn.cursor() as cur:
            cur.execute("""SELECT c.id,c.title,t.id,t.request_id,t.question,JSON_UNQUOTE(JSON_EXTRACT(t.response,'$.content')) FROM assistant_conversations c
                LEFT JOIN assistant_turns t ON t.conversation_id=c.id WHERE c.owner=%s AND
                (c.title LIKE %s ESCAPE '!' OR t.question LIKE %s ESCAPE '!' OR JSON_UNQUOTE(JSON_EXTRACT(t.response,'$.content')) LIKE %s ESCAPE '!')
                ORDER BY c.updated_at DESC,t.id DESC LIMIT 50""",(owner,pattern,pattern,pattern))
            result=[]
            for cid,title,tid,rid,question,answer in cur.fetchall():
                role='user' if term.lower() in (question or '').lower() else 'assistant'
                text=(question if role=='user' else answer) or title
                pos=max(0,text.lower().find(term.lower())-30)
                result.append(dict(conversationId=cid,title=title,turnId=tid,requestId=rid,role=role,snippet=text[pos:pos+180]))
            return result

    def cancel(self,owner,cid,rid,question=None):
        if not isinstance(rid,str) or not 1<=len(rid)<=64: raise AnalysisError('INVALID_ARGUMENT','请求编号不正确')
        if question is not None and (not isinstance(question,str) or not 1<=len(question)<=4000): raise AnalysisError('INVALID_ARGUMENT','问题格式不正确')
        with get_db_connection() as conn,conn.cursor() as cur:
            self._find(cur,owner,cid,lock=True)
            # 取消请求可能先于提问到达。先登记取消状态，迟到的提问便不会启动模型。
            if question is not None:
                cur.execute("INSERT IGNORE INTO assistant_turns(conversation_id,request_id,fingerprint,question,status) VALUES(%s,%s,'cancelled-before-start',%s,'cancelled')",(cid,rid,question))
            cur.execute("UPDATE assistant_turns SET status='cancelled',updated_at=NOW() WHERE conversation_id=%s AND request_id=%s AND status='pending'",(cid,rid));conn.commit()
        return self.get(owner,cid)

    def active(self,owner,cid,rid):
        with get_db_connection() as conn,conn.cursor() as cur:
            self._find(cur,owner,cid)
            cur.execute('SELECT status FROM assistant_turns WHERE conversation_id=%s AND request_id=%s',(cid,rid));row=cur.fetchone()
            # 仅允许仍在生成中的轮次继续推送，取消和已完成状态均终止后续工作。
            return bool(row and row[0]=='pending')

    def progress(self,owner,cid,rid,response):
        import json
        with get_db_connection() as conn,conn.cursor() as cur:
            self._find(cur,owner,cid)
            # 条件更新只接受未结束轮次的进度，迟到的分片不能覆盖最终答复。
            cur.execute("UPDATE assistant_turns SET response=%s,updated_at=NOW() WHERE conversation_id=%s AND request_id=%s AND status='pending'",(json.dumps(response,ensure_ascii=False),cid,rid));conn.commit()
