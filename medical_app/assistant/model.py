"""DeepSeek 外部服务适配。"""
import os
from dotenv import dotenv_values
from openai import OpenAI
from ..db import ROOT


class DeepSeekModel:
    def __init__(self):
        key = (os.getenv('DEEPSEEK_API_KEY') or dotenv_values(ROOT / '.env').get('DEEPSEEK_API_KEY') or '').strip()
        self.client = OpenAI(api_key=key, base_url='https://api.deepseek.com', timeout=35, max_retries=0) if key else None

    def complete(self, messages, tools):
        if self.client is None:
            raise RuntimeError('未配置 DeepSeek API Key')
        message = self.client.chat.completions.create(model=os.getenv('DEEPSEEK_MODEL', 'deepseek-chat'),
            messages=messages, tools=tools, temperature=0.2, max_tokens=1800).choices[0].message
        return message.model_dump(exclude_none=True)


    def stream_complete(self, messages, tools, on_text, active):
        import threading
        from .contracts import AnalysisError
        if self.client is None: raise RuntimeError('未配置 DeepSeek API Key')
        content=''; calls={}; done=threading.Event()
        stream=self.client.chat.completions.create(model=os.getenv('DEEPSEEK_MODEL','deepseek-chat'),messages=messages,tools=tools,temperature=0.2,max_tokens=1800,stream=True)
        def watch():
            while not done.wait(.5):
                try:
                    if not active(): stream.close(); return
                except Exception: stream.close(); return
        threading.Thread(target=watch,daemon=True).start()
        try:
            with stream:
                for chunk in stream:
                    if not active(): raise AnalysisError('REQUEST_CANCELLED','已停止生成',409)
                    if not chunk.choices: continue
                    delta=chunk.choices[0].delta
                    if delta.content:
                        content+=delta.content
                        if not calls: on_text(content)
                    for fragment in delta.tool_calls or []:
                        call=calls.setdefault(fragment.index,{'id':'','type':'function','function':{'name':'','arguments':''}})
                        if fragment.id: call['id']+=fragment.id
                        if fragment.function:
                            call['function']['name']+=fragment.function.name or ''
                            call['function']['arguments']+=fragment.function.arguments or ''
        finally: done.set()
        if not active(): raise AnalysisError('REQUEST_CANCELLED','已停止生成',409)
        return {'role':'assistant','content':content or None,**({'tool_calls':[calls[i] for i in sorted(calls)]} if calls else {})}
