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


if __name__ == '__main__':
    unittest.main()
