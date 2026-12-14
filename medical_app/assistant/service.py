"""管理会话生命周期，模型调用和工具执行由 AnalysisTurn 负责。"""
import time
from copy import deepcopy

from .contracts import AnalysisError
from .dialogue import AnalysisTurn
from .tools import normalize_context


class ChatService:
    """从构造函数注入仓储和模型，测试可用替身模拟断网、重试和取消。"""
    def __init__(self, repository, model):
        self.repository, self.model = repository, model

    def answer(self, owner, cid, rid, question, reply_to=None, entry_context=None, on_progress=None):
        _, cached = self.repository.begin(owner, cid, rid, question, reply_to, entry_context)
        if cached is not None:
            return cached
        try:
            conversation = self.repository.get(owner, cid)
            context = deepcopy(conversation["context"])
            # 追问历史卡片时从该卡片恢复分析范围，避免套用后来更改的筛选条件。
            if reply_to:
                context = deepcopy(self.repository.reference(owner, cid, reply_to)["context"])
                if reply_to.get("refreshLatest"):
                    context.pop("versionId", None)
            if entry_context is not None:
                context = deepcopy(entry_context)
            context = normalize_context(context)
            entry_scope = deepcopy(context) if entry_context is not None else None
            turn = AnalysisTurn(context)
            if entry_scope is not None and context.get("chartId"):
                turn.collect("query_chart", {})

            def active():
                return self.repository.active(owner, cid, rid)

            last = 0.0

            def progress(text):
                nonlocal last
                now = time.monotonic()
                if now - last < .25:
                    return
                last = now
                value = dict(type="partial", content=text, evidence=deepcopy(turn.evidence),
                             context=deepcopy(turn.context), conversationId=cid, requestId=rid)
                self.repository.progress(owner, cid, rid, value)
                if on_progress:
                    on_progress(value)

            content, mode = turn.run(self.model, conversation["messages"], rid, question, progress, active)
            if not active():
                raise AnalysisError("REQUEST_CANCELLED", "已停止生成", 409)
            # 从图表发起的提问保留入口范围，模型中途的辅助查询不能覆盖它。
            context = entry_scope if entry_scope is not None else turn.context
            response = dict(type="response", content=content, evidence=turn.evidence, context=context,
                            answerMode=mode, conversationId=cid, requestId=rid)
            self.repository.complete(owner, cid, rid, context, response)
            return response
        except Exception:
            self.repository.fail(cid, rid)
            raise
