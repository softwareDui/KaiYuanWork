"""统计门面：以指定版本为依据，复用现有统计和变更计算。"""
from utils import stats
from medical_app.tracking import engine
from .contracts import AnalysisError, integer, normalize_filters
from .snapshots import SnapshotRepository
from .cards import change_card

TOPICS = ('overview', 'disease', 'age', 'gender', 'department', 'hospital', 'body')
DIMENSIONS = {'disease': 'type', 'gender': 'gender', 'department': 'department', 'hospital': 'docHospital'}


def filtered(rows, filters):
    return [row for row in rows if engine.match_denominator(row, filters)]


class AnalysisService:
    def __init__(self, snapshots=None):
        self.snapshots = snapshots or SnapshotRepository()

    @staticmethod
    def context(snapshot, filters):
        return {'versionId': snapshot['versionId'], 'latestVersionId': snapshot['latestVersionId'],
                'filters': filters, 'filterText': stats.describe_filters(filters), 'source': 'live'}

    def statistics(self, payload):
        filters = normalize_filters(payload.get('filters'))
        topic = payload.get('topic', 'overview')
        if topic not in TOPICS:
            raise AnalysisError('INVALID_ARGUMENT', '不支持的统计主题')
        top_n = integer(payload.get('topN', 10), 'topN', 1, 100)
        include_ties = payload.get('includeTies', True)
        if not isinstance(include_ties, bool):
            raise AnalysisError('INVALID_ARGUMENT', 'includeTies 必须为布尔值')
        target = payload.get('targetDisease')
        if target is not None and (not isinstance(target, str) or len(target) > 255):
            raise AnalysisError('INVALID_ARGUMENT', '目标病种格式错误')
        snapshot = self.snapshots.load(payload.get('versionId'))
        overview = stats.build_overview(filters, cases=filtered(snapshot['rows'], filters))
        total = overview['total']
        result = {'topic': topic, 'total': total}
        if topic == 'overview':
            result.update({key: overview[key] for key in ('kpi', 'age', 'gender', 'disease', 'department', 'hospital', 'body')})
        elif topic == 'body':
            result['items'] = overview['body']['items']
        else:
            data = overview[topic]
            denominator = data.get('denominator', total)
            if topic == 'gender':
                items = [{'name': label, 'value': data[key]} for label, key in
                         (('男', 'male'), ('女', 'female'), ('未知', 'unknown'))]
            else:
                items = data['bins' if topic == 'age' else 'items']
            ranked = sorted(items, key=lambda row: (-row['value'], row['name']))
            output, last, rank = [], None, 0
            for index, item in enumerate(ranked):
                if not target and index >= top_n and (not include_ties or item['value'] != ranked[top_n - 1]['value']):
                    break
                if last != item['value']:
                    rank = index + 1
                last = item['value']
                output.append({'name': item['name'], 'count': item['value'], 'rank': rank,
                               'sharePct': item['value'] * 100 / denominator if denominator else None})
            if target and topic == 'disease':
                output = [item for item in output if item['name'] == target]
                if not output:
                    raise AnalysisError('CATEGORY_NOT_FOUND', '当前范围中没有该病种，请查询实际病种选项')
            result.update(items=output, denominator=denominator, isTruncated=len(output) < len(ranked))
            if topic == 'age':
                result.update(missing=data['missing'], valid=data['valid'])
            if topic == 'hospital':
                result['cr5'] = data['cr5']
        context = self.context(snapshot, filters)
        if target:
            context['targetDisease'] = target
        return {'context': context, 'result': result, 'actions': []}

    def groups(self, payload):
        base = normalize_filters(payload.get('baseFilters'))
        dimension = payload.get('dimension', 'disease')
        if dimension not in DIMENSIONS:
            raise AnalysisError('INVALID_ARGUMENT', '不支持的比较维度')
        groups = payload.get('groups')
        if not isinstance(groups, list) or len(groups) != 2 or any(not isinstance(g, dict) for g in groups):
            raise AnalysisError('INVALID_ARGUMENT', '需要两个人群分组')
        if any(not isinstance(g.get('filters', {}), dict) for g in groups):
            raise AnalysisError('INVALID_FILTER', '分组筛选必须为对象')
        group_filters = [normalize_filters({**base, **g.get('filters', {})}) for g in groups]
        snapshot = self.snapshots.load(payload.get('versionId'))
        selections = [filtered(snapshot['rows'], f) for f in group_filters]
        result = stats.group_compare(*group_filters, dimension=DIMENSIONS[dimension],
            limit=integer(payload.get('topN', 10), 'topN', 1, 100), cases_a=selections[0], cases_b=selections[1])
        for index, group in enumerate(result['groups']):
            label = groups[index].get('label') or ('A组' if index == 0 else 'B组')
            if not isinstance(label, str) or len(label) > 100:
                raise AnalysisError('INVALID_ARGUMENT', '分组名称过长或格式错误')
            group.update(label=label, filters=group_filters[index])
            for item in group['items']:
                item['sharePct'] = item['count'] * 100 / group['total'] if group['total'] else None
        first, second = result['groups']
        result['differences'] = [{'name': a['name'], 'countDelta': b['count'] - a['count'],
            'shareDeltaPp': b['sharePct'] - a['sharePct'] if a['sharePct'] is not None and b['sharePct'] is not None else None}
            for a, b in zip(first['items'], second['items'])]
        result['dimension'] = dimension
        return {'context': self.context(snapshot, base), 'result': result, 'actions': []}

    def versions(self):
        versions = self.snapshots.versions()
        return {'items': [{key: v.get(key) for key in ('id', 'versionLabel', 'createdAt', 'description', 'totalRecords', 'opType')}
                          for v in versions], 'latestVersionId': versions[-1]['id'] if versions else None}

    def options(self, version_id=None):
        snapshot = self.snapshots.load(version_id)
        rows = filtered(snapshot['rows'], {})
        return {'versionId': snapshot['versionId'], 'topics': list(TOPICS), 'dimensions': list(DIMENSIONS),
                **{key: sorted({r.get(column) for r in rows if r.get(column)}) for key, column in
                   (('disease', 'type'), ('department', 'department'), ('hospital', 'docHospital'))},
                'gender': ['男', '女'], 'ageBands': ['0-10', '10-20', '20-30', '30-40', '40-50', '50-60', '60+']}

    def changes(self, payload):
        filters = normalize_filters(payload.get('filters'))
        versions = self.snapshots.versions()
        ids = [v['id'] for v in versions]
        start = integer(payload.get('fromVersionId'), 'fromVersionId')
        end = integer(payload.get('toVersionId'), 'toVersionId')
        if start not in ids or end not in ids:
            raise AnalysisError('VERSION_NOT_FOUND', '指定版本不存在', 404)
        if start > end:
            raise AnalysisError('INVALID_VERSION_RANGE', '起点版本不能晚于终点版本')
        target = payload.get('targetDisease')
        if target is not None and (not isinstance(target, str) or len(target) > 255):
            raise AnalysisError('INVALID_ARGUMENT', '目标病种格式错误')
        metric = payload.get('metric', 'share')
        if metric not in ('count', 'share'):
            raise AnalysisError('INVALID_ARGUMENT', 'metric 仅支持 count 或 share')
        comparison = engine.compare_tracking_versions(target, start, end, filters)
        actual = comparison.get('context', {})
        if (actual.get('fromVersion', {}).get('id'), actual.get('toVersion', {}).get('id')) != (start, end):
            raise AnalysisError('VERSION_NOT_FOUND', '实际查询版本与指定版本不符', 409)
        batches = comparison['batches']
        operation = payload.get('operationKey')
        if operation and not any(b['operationKey'] == operation for b in batches):
            raise AnalysisError('OPERATION_OUT_OF_RANGE', '指定批次不属于这个版本区间')
        summary = comparison['summary']
        residual = {key: sum(b[field] for b in batches if b['opType'] == 'unrecorded') for key, field in
                    (('numerator', 'numNet'), ('denominator', 'denNet'))}
        for key, field in (('numerator', 'numNet'), ('denominator', 'denNet')):
            summary[key]['closureOk'] = sum(b[field] for b in batches) == summary[key]['net']
        result = {'topic': 'changes', 'metric': metric, 'summary': summary,
                  'batches': batches, 'unattributed': residual, 'warnings': comparison['warnings'],
                  'hasComparison': start != end, 'narrative': comparison['narrative']}
        context = {'source': 'live', 'versionId': end, 'latestVersionId': actual['latestVersionId'],
                   'fromVersionId': start, 'toVersionId': end, 'targetDisease': target,
                   'filters': filters, 'filterText': stats.describe_filters(filters), 'operationKey': operation}
        context['metric'] = metric
        result['card'] = change_card(context, summary, batches, comparison['warnings'])
        actions = []
        action_batches = sorted(batches, key=lambda item: item['operationKey'] != operation) if operation else batches
        for batch in action_batches:
            if batch['opType'] == 'unrecorded':
                continue
            for scope in ('all', 'denominator'):
                actions.append({'label': '查看对应批次' if scope == 'all' else '核对分母',
                                'operationKey': batch['operationKey'], 'scope': scope, 'path': '/change-trace',
                                'query': trace_query(context, batch['operationKey'], scope)})
        actions.append({'label': '查看完整批次列表', 'scope': 'all', 'path': '/change-trace',
                        'query': trace_query(context)})
        return {'context': context, 'result': result, 'actions': actions}

    def dashboard(self, filters):
        """大屏、助手共用快照，防止当前图表与版本标签错配。"""
        filters = normalize_filters(filters)
        snapshot = self.snapshots.load()
        rows = filtered(snapshot['rows'], filters)
        overview = stats.build_overview(filters, cases=rows)
        current = {i['name']: i['value'] for i in overview['disease']['items']}
        previous_rows = snapshot['previousRows']
        previous = stats.build_overview(filters, cases=filtered(previous_rows, filters)) if previous_rows is not None else None
        before = {i['name']: i['value'] for i in previous['disease']['items']} if previous else {}
        def share(count, total):
            return 100 * count / total if total else None
        deltas = {}
        for disease in current.keys() | before.keys():
            now = share(current.get(disease, 0), len(rows))
            old = share(before.get(disease, 0), previous['total']) if previous else now
            deltas[disease] = {'count': current.get(disease, 0), 'share': now,
                'countDelta': current.get(disease, 0) - before.get(disease, 0) if previous else 0,
                'shareDeltaPp': now - old if now is not None and old is not None else None}
        def version(number, metadata):
            if number is None:
                return None
            metadata = metadata or {}
            return {'id': number, 'versionLabel': metadata.get('versionLabel', f'V{number}'),
                    'createdAt': metadata.get('createdAt'), 'description': metadata.get('description'),
                    'opTypeLabel': engine.OP_TYPE_LABELS.get(metadata.get('opType'), metadata.get('opType'))}
        tracking = {'hasComparison': previous is not None, 'currentVersion': version(snapshot['versionId'], snapshot.get('versionMeta')),
                    'previousVersion': version(snapshot['previousVersionId'], snapshot.get('previousVersionMeta')),
                    'totalDelta': len(rows) - previous['total'] if previous else 0, 'diseaseDeltas': deltas}
        overview.update(tracking=tracking, analysisContext=self.context(snapshot, filters))
        return overview, tracking, rows


def trace_query(context, operation=None, scope='all'):
    query = {'target': context.get('targetDisease') or '', 'from': context['fromVersionId'],
             'to': context['toVersionId'], 'scope': scope}
    if operation:
        query['operation'] = operation
    for key, route_key in (('ageBand', 'f_age'), ('gender', 'f_gender'), ('disease', 'f_disease'), ('time', 'f_time')):
        if context['filters'].get(key):
            query[route_key] = ','.join(context['filters'][key])
    # 追踪页还原完整条件（包括年龄范围、科室、医院）。
    import json
    query['analysisFilters'] = json.dumps(context['filters'], ensure_ascii=False)
    return query
