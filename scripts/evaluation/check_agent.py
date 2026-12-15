"""Local FlowPay integration check: python -m scripts.evaluation.check_agent."""
import json
import unittest
from unittest.mock import patch
from openai.types.chat import ChatCompletion
from traceclue.core.config import load_settings
from traceclue.core.execution.contracts import TurnInput
from traceclue.core.execution.resources import RuntimeResources
from traceclue.core.execution.runtime import AgentRuntime
from traceclue.core.llm.embedding.ollama import retrieval_input
from traceclue.router import create_stage

QUERY = '我们遇到了这种情况：这个账户使用自己的 Production Key 查询另一个 Account 所属的那笔支付，请求得到 FP-4041。请问FP-4041 是否能证明 Payment ID 不存在，以及应如何判断这次访问？'


class ChatFixture:
    capabilities = {}

    def prepare(self, messages, tools):
        return dict(messages=messages, tools=tools)

    async def invoke(self, request, on_chunk):
        last = request['messages'][-1]
        if last['role'] == 'tool':
            self.result = json.loads(last['content'])
            msg = dict(role='assistant', content='查询完成。')
            finish = 'stop'
        else:
            call = dict(name='search_documents', arguments=json.dumps(dict(query=QUERY, limit=5)))
            msg = dict(role='assistant', tool_calls=[dict(id='q1', type='function', function=call)])
            finish = 'tool_calls'
        return ChatCompletion.model_validate(dict(id='test', object='chat.completion', created=0,
            model='local', choices=[dict(index=0, finish_reason=finish, message=msg)]))


class Trace:
    async def emit(self, kind, payload, *args, **kwargs):
        if kind == 'knowledge.response':
            self.ids = [p['id'] for p in payload['results']]


class AgentSearch(unittest.IsolatedAsyncioTestCase):
    async def check_mode(self, mode, expected):
        with patch.dict('os.environ', TRACECLUE_RETRIEVAL_STRATEGY=mode):
            settings = load_settings()
        resources = RuntimeResources.from_settings(settings)
        self.addCleanup(resources.close)
        trace, model = Trace(), ChatFixture()
        runtime = AgentRuntime(trace, resources.source_client, resources.document_retriever(trace),
                               settings.knowledge_collection_id)
        stage = create_stage('s3', model, retrieval_input)
        await stage.run(TurnInput(QUERY, [], {}), runtime)
        ids = [p['id'] for p in model.result['passages']]
        self.assertEqual(ids, trace.ids)
        self.assertEqual(ids, expected)

    async def test_default(self):
        await self.check_mode('', ['doc:KB-API-014#c006', 'doc:KB-TS-012#c007', 'doc:KB-TS-012#c003',
                               'doc:KB-TS-012#c004', 'doc:KB-API-013#c005'])

    async def test_dense(self):
        await self.check_mode('dense', ['doc:KB-API-014#c006', 'doc:KB-TS-012#c003',
            'doc:KB-TS-006#c004', 'doc:KB-TS-006#c005', 'doc:KB-API-013#c005'])

    async def test_bm25(self):
        await self.check_mode('bm25', ['doc:KB-TS-012#c007', 'doc:KB-BR-002#c006',
            'doc:KB-API-014#c006', 'doc:KB-BR-001#c002', 'doc:KB-API-010#c001'])


if __name__ == '__main__':
    unittest.main()
