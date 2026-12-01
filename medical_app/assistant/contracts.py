"""HTTP 和模型工具共用的查询边界。"""
from copy import deepcopy


class AnalysisError(ValueError):
    def __init__(self, kind, message, status=422):
        super().__init__(message)
        self.kind, self.status = kind, status


def integer(value, name, minimum=1, maximum=2147483647):
    if isinstance(value, bool):
        raise AnalysisError('INVALID_ARGUMENT', f'{name} 必须为整数')
    try:
        result = int(value)
        if str(result) != str(value) or not minimum <= result <= maximum:
            raise ValueError()
        return result
    except (ValueError, TypeError):
        raise AnalysisError('INVALID_ARGUMENT', f'{name} 必须为 {minimum}—{maximum} 的整数')


def normalize_filters(value=None):
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise AnalysisError('INVALID_FILTER', '筛选条件必须为对象')
    aliases = {'type': 'disease', 'docHospital': 'hospital'}
    result = {}
    for original, values in value.items():
        key = aliases.get(original, original)
        if key not in ('gender', 'disease', 'department', 'hospital', 'ageBand', 'time', 'ageMin', 'ageMax'):
            raise AnalysisError('INVALID_FILTER', f'不支持的筛选条件：{key}')
        if key in ('ageMin', 'ageMax'):
            if values is not None:
                result[key] = integer(values, key, 0, 200)
            continue
        if not isinstance(values, list) or len(values) > 100 or any(not isinstance(v, str) or not v or len(v) > 255 for v in values):
            raise AnalysisError('INVALID_FILTER', f'{key} 必须为字符串列表')
        if key == 'gender' and any(v not in ('男', '女') for v in values):
            raise AnalysisError('INVALID_FILTER', '性别仅支持男、女')
        if key == 'ageBand':
            from utils.stats import parse_age_band
            if any(not parse_age_band(v) or parse_age_band(v)[0] >= parse_age_band(v)[1] for v in values):
                raise AnalysisError('INVALID_FILTER', '年龄段格式不正确')
        if values:
            result[key] = list(dict.fromkeys(values))
    if result.get('ageMin', 0) > result.get('ageMax', 200):
        raise AnalysisError('INVALID_FILTER', '年龄下限不能大于上限')
    return result


def merge_filters(current, changes, reset=False):
    if not isinstance(changes, dict):
        raise AnalysisError('INVALID_FILTER', '筛选更新必须为对象')
    result = {} if reset else deepcopy(current or {})
    for key, value in changes.items():
        if value in (None, []):
            result.pop(key, None)
        else:
            result[key] = value
    return normalize_filters(result)
