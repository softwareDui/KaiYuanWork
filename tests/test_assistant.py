import unittest
from unittest.mock import patch

from medical_app import create_app
from medical_app.assistant.analysis import AnalysisService
from medical_app.assistant.contracts import AnalysisError, merge_filters


class Snapshots:
    def __init__(self, rows):
        self.rows = rows

    def load(self, version_id=None):
        if version_id not in (None, 1):
            raise AnalysisError('VERSION_NOT_FOUND', '版本不存在', 404)
        return {'versionId': 1, 'latestVersionId': 1, 'previousVersionId': None,
                'rows': self.rows, 'previousRows': None}

    def versions(self):
        return [{'id': 1, 'versionLabel': 'V1'}]


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(id=i, type=disease, gender=gender, age=age,
                          department='内科', docHospital='医院', time='01.01',
                          height=height, weight=weight, is_mock=0)
                     for i, (disease, gender, age, height, weight) in enumerate([
                         ('感冒', '女', '30', '160', None),
                         ('感冒', '男', '60', None, '70'),
                         ('高血压', '女', '未知', '170', '60'),
                         ('高血压', '男', '60', None, None)])]
        self.service = AnalysisService(Snapshots(self.rows))

    def test_ties_keep_full_denominator_and_unknown_ages(self):
        data = self.service.statistics({'topic': 'disease', 'topN': 1})
        self.assertEqual(len(data['result']['items']), 2)
        self.assertEqual(data['result']['denominator'], 4)
        self.assertEqual(data['result']['items'][0]['sharePct'], 50)
        self.assertEqual([r['rank'] for r in data['result']['items']], [1, 1])
        age = self.service.statistics({'topic': 'age'})['result']
        self.assertEqual(age['denominator'], 3)
        self.assertEqual(age['missing'], 1)
        hospital = self.service.statistics({'topic': 'hospital'})['result']
        self.assertEqual(hospital['cr5'], 100)

    def test_empty_samples_and_body_valid_counts(self):
        empty = self.service.statistics({'topic': 'gender', 'filters': {'ageMin': 100}})
        self.assertEqual(empty['result']['total'], 0)
        self.assertTrue(all(i['sharePct'] is None for i in empty['result']['items']))
        body = self.service.statistics({'topic': 'body'})['result']['items']
        cold = next(i for i in body if i['name'] == '感冒')
        self.assertEqual((cold['heightValid'], cold['weightValid']), (1, 1))

    def test_groups_share_version_and_override_common_filter(self):
        data = self.service.groups({'dimension': 'disease',
            'baseFilters': {'gender': ['女']}, 'groups': [
                {'key': 'A', 'label': '女性', 'filters': {'gender': ['女']}},
                {'key': 'B', 'label': '男性', 'filters': {'gender': ['男']}}]})
        self.assertEqual([g['total'] for g in data['result']['groups']], [2, 2])
        self.assertEqual(data['context']['versionId'], 1)

    def test_validation_and_filter_reset(self):
        for payload in ({'versionId': 999}, {'topic': 'sql'},
                        {'filters': {'dateStart': '2026-01-01'}},
                        {'filters': {'ageMin': 60, 'ageMax': 30}}):
            with self.subTest(payload=payload), self.assertRaises(AnalysisError):
                self.service.statistics(payload)
        self.assertEqual(merge_filters({'gender': ['女'], 'ageMin': 60}, {'gender': []}), {'ageMin': 60})
        self.assertEqual(merge_filters({'gender': ['女']}, {}, reset=True), {})

    def test_routes_have_structured_errors(self):
        client = create_app(initialize=False).test_client()
        with patch('medical_app.assistant.routes.analysis', self.service):
            response = client.post('/assistant/statistics', json={'versionId': 999})
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json['error']['type'], 'VERSION_NOT_FOUND')
            self.assertEqual(client.post('/assistant/statistics', json={'topic':'disease'}).status_code, 200)

    def test_change_adapter_preserves_denominator_and_distinct_batch_actions(self):
        import test_tracking
        from unittest.mock import Mock
        fixture = test_tracking.TrackingEngineTests()
        fixture.setUp()
        snapshots = Mock()
        snapshots.versions.return_value = fixture.versions
        service = AnalysisService(snapshots)
        with fixture._patched_engine():
            data = service.changes({'fromVersionId':100,'toVersionId':102,'targetDisease':'感冒'})
            self.assertEqual(data['result']['summary']['share']['diffPp'], 12)
            self.assertEqual(data['result']['summary']['denominator']['after'], 125)
            self.assertTrue(data['result']['summary']['numerator']['closureOk'])
            scopes = {action['query']['scope'] for action in data['actions']}
            self.assertEqual(scopes, {'denominator','all'})
            self.assertEqual(len({action['query']['operation'] for action in data['actions'] if 'operation' in action['query']}), 2)
            with self.assertRaises(AnalysisError):
                service.changes({'fromVersionId':100,'toVersionId':999,'targetDisease':'感冒'})
            with self.assertRaises(AnalysisError):
                service.changes({'fromVersionId':102,'toVersionId':100,'targetDisease':'感冒'})
            with self.assertRaises(AnalysisError):
                service.changes({'fromVersionId':100,'toVersionId':102,'operationKey':'nonexistent'})

    def test_contribution_card_top_batches_and_remaining_closure(self):
        from medical_app.assistant.cards import change_card
        batches=[dict(operationKey=str(i),opType='crawl',numNet=i,denNet=i*2,shareImpactPp=i,shareImpactExact=i+.001) for i in range(5)]
        summary={'numerator':{'before':10,'after':20,'net':10},'denominator':{'before':100,'after':120},'share':{'before':10,'after':100/6,'diffPp':100/6-10,'calculable':True}}
        card=change_card({'fromVersionId':1,'toVersionId':2,'targetDisease':'感冒','operationKey':'0'},summary,batches,[])
        self.assertEqual([b['operationKey'] for b in card['batches']],['0','4','3'])
        self.assertEqual(card['others']['count'],2)
        self.assertEqual(card['others']['numNet'],3)
        self.assertAlmostEqual(card['others']['shareImpactPp'],3.002)
        self.assertIn('构成比',card['headline'])
        self.assertEqual(sum(b['numNet'] for b in card['batches'])+card['others']['numNet'],10)


if __name__ == '__main__':
    unittest.main()
