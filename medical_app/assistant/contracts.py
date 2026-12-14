"""HTTP 和模型工具共用的查询边界。"""
from copy import deepcopy


class AnalysisError(ValueError):
    # 区分机器可读的错误类型和面向用户的消息，HTTP 与实时对话可共用同一异常。
    def __init__(self, kind, message, status=422):
        super().__init__(message)
        self.kind, self.status = kind, status


def integer(value, name, minimum=1, maximum=2147483647):
    if isinstance(value, bool):
        raise AnalysisError('INVALID_ARGUMENT', f'{name} 必须为整数')
    try:
        result = int(value)
        # 转换后再核对原文，避免小数被截断后误用为版本号或页码。
        if str(result) != str(value) or not minimum <= result <= maximum:
            raise ValueError()
        return result
    except (ValueError, TypeError):
        raise AnalysisError('INVALID_ARGUMENT', f'{name} 必须为 {minimum}—{maximum} 的整数')
