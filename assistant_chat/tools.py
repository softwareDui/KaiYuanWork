"""模型工具注册表和固定 HTTP 适配。"""
import os
from copy import deepcopy
import requests
from medical_app.assistant.contracts import AnalysisError, merge_filters

FILTERS = {'type': 'object', 'additionalProperties': False, 'properties': {
    **{key: {'type': 'array', 'items': {'type': 'string'}} for key in
       ('gender', 'disease', 'department', 'hospital', 'ageBand', 'time')},
    'ageMin': {'type': ['integer', 'null'], 'minimum': 0, 'maximum': 200},
    'ageMax': {'type': ['integer', 'null'], 'minimum': 0, 'maximum': 200}}}
COMMON = {'filters': {**FILTERS, 'description': '对当前会话筛选的更新；未出现的字段保留，空数组或null清除该字段。'},
          'resetFilters': {'type': 'boolean', 'description': '用户明确恢复全部病例时为true。'},
          'useLatest': {'type': 'boolean', 'description': '仅当用户要求使用最新数据时为true。'}}


def tool(name, description, properties, required=None):
    return {'type': 'function', 'function': {'name': name, 'description': description,
        'parameters': {'type': 'object', 'properties': properties, 'additionalProperties': False,
                       'required': required or []}}}


TOOLS = [
    tool('get_analysis_options', '读取实际存在的病种、科室、医院及支持的查询选项。', {}),
    tool('list_data_versions', '列出数据库真实的数据版本，版本提交日期不是病例就诊日期。', {}),
    tool('query_statistics', '查询系统真实统计：数量、排行、占比、年龄/性别分布、科室/医院或身高体重。后续追问继承主题和筛选。', {
        **COMMON, 'topic': {'type': 'string', 'enum': ['overview', 'disease', 'age', 'gender', 'department', 'hospital', 'body']},
        'topN': {'type': 'integer', 'minimum': 1, 'maximum': 100},
        'targetDisease': {'type': ['string', 'null'], 'description': '解释指定病种占比时填写，不改变分母；恢复排行时传null。'}}),
    tool('compare_groups', '比较两个人群，返回组内占比和百分点差。用户说和男性比较时明确给出男女两组，组条件覆盖共同筛选。', {
        **COMMON, 'dimension': {'type': 'string', 'enum': ['disease', 'gender', 'department', 'hospital']},
        'groups': {'type': 'array', 'minItems': 2, 'maxItems': 2, 'items': {'type': 'object', 'properties': {
            'label': {'type': 'string'}, 'filters': FILTERS}, 'required': ['label', 'filters'], 'additionalProperties': False}}}),
    tool('explain_changes', '解释两个明确版本间的病例数或病种占比变化以及批次贡献；只有一个版本时只能解释现状。', {
        **COMMON, 'targetDisease': {'type': ['string', 'null']},
        'fromVersionId': {'type': 'integer', 'minimum': 1}, 'toVersionId': {'type': 'integer', 'minimum': 1},
        'metric': {'type': 'string', 'enum': ['count', 'share']},
        'operationKey': {'type': ['string', 'null']}})
]


class AnalysisGateway:
    def __init__(self, base_url=None):
        self.base_url = (base_url or os.getenv('ASSISTANT_API_URL', 'http://127.0.0.1:5000')).rstrip('/')

    def query(self, path, payload=None):
        try:
            response = (requests.get(self.base_url + path, timeout=(3, 20), params=payload)
                        if path in ('/assistant/options', '/assistant/versions')
                        else requests.post(self.base_url + path, json=payload, timeout=(3, 20)))
            data = response.json()
            if response.status_code != 200 or data.get('code') != 200:
                error = data.get('error', {})
                raise AnalysisError(error.get('type', 'QUERY_FAILED'), error.get('message', '数据查询失败'), response.status_code)
            return data['data']
        except (requests.RequestException, ValueError) as error:
            if isinstance(error, AnalysisError):
                raise
            raise AnalysisError('DATA_SERVICE_UNAVAILABLE', '数据服务暂不可用，请稍后重试', 503) from error


def statistics_query(arguments, context, payload, gateway):
    topic = arguments.get('topic', context.get('topic', 'overview'))
    payload.update(topic=topic, topN=arguments.get('topN', 10))
    target = arguments.get('targetDisease', None if arguments.get('resetFilters') else context.get('targetDisease'))
    if target and topic == 'disease':
        payload['targetDisease'] = target
    evidence = gateway.query('/assistant/statistics', payload)
    updated = {**context, **evidence['context'], 'topic': topic, 'mode': 'statistics', 'targetDisease': target}
    for key in ('groups', 'dimension', 'fromVersionId', 'toVersionId', 'operationKey'):
        updated.pop(key, None)
    return evidence, updated


def group_query(arguments, context, payload, gateway):
    groups = arguments.get('groups', context.get('groups'))
    dimension = arguments.get('dimension', context.get('dimension', context.get('topic', 'disease')))
    evidence = gateway.query('/assistant/group-comparisons', {
        'versionId': payload['versionId'], 'baseFilters': payload['filters'],
        'groups': groups, 'dimension': dimension})
    return evidence, {**context, **evidence['context'], 'groups': groups, 'dimension': dimension, 'mode': 'groups'}


def change_query(arguments, context, payload, gateway):
    payload.update({key: arguments.get(key, context.get(key)) for key in
                    ('fromVersionId', 'toVersionId', 'targetDisease', 'operationKey')})
    if arguments.get('useLatest'):
        versions = gateway.query('/assistant/versions')
        if versions['items']:
            payload['toVersionId'] = versions['latestVersionId']
            if payload.get('fromVersionId') is None:
                payload['fromVersionId'] = versions['items'][-2 if len(versions['items']) > 1 else -1]['id']
            payload['operationKey'] = None
    payload['metric'] = arguments.get('metric', context.get('metric', 'share'))
    evidence = gateway.query('/assistant/change-analyses', payload)
    return evidence, {**context, **evidence['context'], 'mode': 'changes', 'metric': payload['metric']}


# 查询策略各自负责参数适配和状态转换；新增能力无需修改传输层或会话存储。
QUERY_STRATEGIES = {
    'query_statistics': statistics_query,
    'compare_groups': group_query,
    'explain_changes': change_query,
}


def execute_tool(name, arguments, context, gateway):
    """只在数据查询成功后返回新的会话状态。"""
    if not isinstance(arguments, dict):
        raise AnalysisError('INVALID_ARGUMENT', '工具参数必须为对象')
    specs = {entry['function']['name']: entry['function']['parameters']['properties'] for entry in TOOLS}
    if name not in specs or set(arguments) - specs[name].keys():
        raise AnalysisError('INVALID_ARGUMENT', '工具或工具参数不存在')
    candidate = deepcopy(context)
    if name == 'list_data_versions':
        return gateway.query('/assistant/versions'), candidate
    if name == 'get_analysis_options':
        return gateway.query('/assistant/options', {'versionId': candidate.get('versionId')}), candidate
    reset = arguments.get('resetFilters', False)
    if not isinstance(reset, bool) or not isinstance(arguments.get('useLatest', False), bool):
        raise AnalysisError('INVALID_ARGUMENT', 'resetFilters/useLatest 必须为布尔值')
    payload = {
        'filters': merge_filters(candidate.get('filters'), arguments.get('filters', {}), reset=reset),
        'versionId': None if arguments.get('useLatest') else candidate.get('versionId'),
    }
    return QUERY_STRATEGIES[name](arguments, candidate, payload, gateway)
