import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from assistant_chat.service import ChatService
from assistant_chat.tools import execute_tool
from medical_app.assistant.contracts import AnalysisError


def call(name, arguments):
    return {'role': 'assistant', 'tool_calls': [{'id': 'tool-1', 'type': 'function',
            'function': {'name': name, 'arguments': json.dumps(arguments)}}]}


class ToolTests(unittest.TestCase):
    def setUp(self):
        self.gateway = Mock()
        self.gateway.query.side_effect = lambda path, body: {
            'context': {'versionId': body.get('versionId') or 2, 'filters': body.get('filters', body.get('baseFilters', {}))},
            'result': {'topic': body.get('topic', 'disease'), 'total': 4, 'items': []}, 'actions': []}

    def test_followup_merge_reset_and_failed_query_preserve_context(self):
        context = {'versionId': 1, 'topic': 'disease', 'filters': {'ageMin': 60}}
        _, female = execute_tool('query_statistics', {'filters': {'gender': ['女']}}, context, self.gateway)
        self.assertEqual(female['filters'], {'ageMin': 60, 'gender': ['女']})
        self.assertEqual(context['filters'], {'ageMin': 60})
        _, reset = execute_tool('query_statistics', {'resetFilters': True}, female, self.gateway)
        self.assertEqual(reset['filters'], {})
        self.assertEqual(reset['versionId'], 1)
        self.gateway.query.side_effect = AnalysisError('QUERY_FAILED', '查询失败')
        with self.assertRaises(AnalysisError):
            execute_tool('query_statistics', {'filters': {'gender': ['男']}}, female, self.gateway)
        self.assertEqual(female['filters']['gender'], ['女'])

    def test_group_conditions_and_unknown_tool(self):
        groups = [{'label': '女性', 'filters': {'gender': ['女']}}, {'label': '男性', 'filters': {'gender': ['男']}}]
        _, context = execute_tool('compare_groups', {'groups': groups},
            {'versionId': 1, 'topic': 'disease', 'filters': {'gender': ['女']}}, self.gateway)
        self.assertEqual(context['mode'], 'groups')
        self.assertEqual(self.gateway.query.call_args.args[1]['groups'], groups)
        with self.assertRaises(AnalysisError):
            execute_tool('run_sql', {}, context, self.gateway)

    def test_model_uses_tools_and_cached_request_does_not_call_model(self):
        repository = Mock()
        repository.begin.return_value = ({'context': {'versionId': 1, 'topic': 'disease', 'filters': {}}}, None)
        repository.get.return_value = {'messages': [{'role': 'user', 'content': '只看女性呢？'}]}
        model = Mock()
        model.complete.side_effect = [call('query_statistics', {'filters': {'gender': ['女']}}),
                                      {'role': 'assistant', 'content': '女性病例统计如下。'}]
        service = ChatService(repository, self.gateway, model)
        result = service.answer('owner', 'chat-A', 'req-1', '只看女性呢？')
        self.assertEqual(result['context']['filters'], {'gender': ['女']})
        self.assertEqual(result['conversationId'], 'chat-A')
        self.assertEqual(len(result['evidence']), 1)
        repository.begin.return_value = ({}, deepcopy(result))
        self.assertEqual(service.answer('owner', 'chat-A', 'req-1', '只看女性呢？'), result)
        self.assertEqual(model.complete.call_count, 2)

    def test_model_failure_keeps_real_evidence(self):
        repository = Mock()
        repository.begin.return_value = ({'context': {'versionId': 1, 'topic': 'disease', 'filters': {}}}, None)
        repository.get.return_value = {'messages': []}
        model = Mock()
        model.complete.side_effect = RuntimeError('offline')
        result = ChatService(repository, self.gateway, model).answer('owner', 'chat', 'req', '解释这张图')
        self.assertEqual(result['answerMode'], 'summary')
        self.assertIn('4 条', result['content'])
        self.assertEqual(len(result['evidence']), 1)

    def test_tool_loop_has_a_total_budget(self):
        repository = Mock()
        repository.begin.return_value = ({'context': {'versionId':1,'topic':'disease','filters':{}}}, None)
        repository.get.return_value = {'messages': []}
        model = Mock()
        response = call('query_statistics', {})
        response['tool_calls'] = [dict(response['tool_calls'][0], id=f'tool-{i}') for i in range(5)]
        model.complete.side_effect = [response, call('query_statistics', {})]
        result = ChatService(repository,self.gateway,model).answer('owner','chat','req','查询数据')
        self.assertEqual(self.gateway.query.call_count, 5)
        self.assertEqual(result['answerMode'], 'summary')


    def test_card_followup_uses_referenced_scope_in_same_conversation(self):
        repo = Mock()
        repo.begin.return_value = ({'context': {'versionId':2,'topic':'disease','filters':{'gender':['女']}}}, None)
        repo.get.return_value = {'messages':[{'role':'assistant','requestId':'original','content':'旧卡片范围'}, {'role':'assistant','requestId':'newer','content':'其他对象51条'}]}
        original = {'context': {'versionId':1,'filters':{'ageMin':60}},
                    'result':{'topic':'disease','total':4}}
        repo.reference.return_value = deepcopy(original)
        model = Mock()
        model.complete.return_value = {'role':'assistant','content':'按原卡片范围解释。'}
        ref = {'requestId':'original','evidenceIndex':0}
        result = ChatService(repo,self.gateway,model).answer('owner','chat','followup','为什么下降了？',ref)
        self.assertEqual(self.gateway.query.call_args.args[1]['filters'], {'ageMin':60})
        self.assertEqual(result['context']['versionId'],1)
        self.assertEqual(result['conversationId'],'chat')
        self.assertEqual(repo.reference.return_value,original)
        self.assertEqual(len(result['evidence']),1)
        messages = model.complete.call_args.args[0]
        self.assertFalse(any(item['content'] == '其他对象51条' for item in messages))
        self.assertIn('ageMin',messages[-1]['content'])

    def test_new_graph_scope_produces_new_evidence_without_mutating_old_scope(self):
        repo = Mock()
        previous = {'versionId':1,'topic':'disease','filters':{}}
        repo.begin.return_value = ({'context':previous},None)
        repo.get.return_value = {'messages':[]}
        new = {'versionId':1,'topic':'disease','filters':{'ageMin':60}}
        gateway = Mock()
        def query(path, body=None):
            if path == '/assistant/contexts': return deepcopy(new)
            return {'context':deepcopy(new),'result':{'topic':'disease','total':2,'items':[]}}
        gateway.query.side_effect = query
        model = Mock()
        model.complete.return_value = {'role':'assistant','content':'新的年龄筛选范围。'}
        result = ChatService(repo,gateway,model).answer('owner','chat','new','解释这张图',entry_context=new)
        self.assertEqual(result['context']['filters'],{'ageMin':60})
        self.assertEqual(result['evidence'][0]['result']['total'],2)
        self.assertEqual(previous['filters'],{})

    def test_refresh_latest_keeps_original_card_range_immutable(self):
        repo = Mock()
        repo.begin.return_value = ({'context':{'versionId':2,'topic':'disease','filters':{}}},None)
        repo.get.return_value = {'messages':[]}
        original = {'context':{'source':'live','versionId':1,'fromVersionId':1,'toVersionId':1,'targetDisease':'感冒','filters':{'gender':['女']}},'result':{'topic':'changes','metric':'share'}}
        repo.reference.return_value = deepcopy(original)
        gateway = Mock()
        def query(path, body=None):
            if path == '/assistant/versions': return {'latestVersionId':3}
            self.assertEqual((body['fromVersionId'],body['toVersionId']),(1,3))
            return {'context':{**original['context'],'versionId':3,'toVersionId':3},'result':{'topic':'changes','narrative':'更新解释'}}
        gateway.query.side_effect = query
        model=Mock();model.complete.return_value={'role':'assistant','content':'更新后的解释'}
        result=ChatService(repo,gateway,model).answer('owner','chat','new','按新版本重新解释',{'requestId':'old','evidenceIndex':0,'refreshLatest':True})
        self.assertEqual(result['context']['toVersionId'],3)
        self.assertEqual(result['context']['fromVersionId'],1)
        self.assertEqual(repo.reference.return_value,original)
        self.assertEqual(result['requestId'],'new')


if __name__ == '__main__':
    unittest.main()
