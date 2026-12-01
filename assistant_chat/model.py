"""DeepSeek 外部服务适配。"""
import os
from openai import OpenAI


class DeepSeekModel:
    def __init__(self):
        key = os.getenv('DEEPSEEK_API_KEY', '').strip()
        self.client = OpenAI(api_key=key, base_url='https://api.deepseek.com', timeout=35, max_retries=0) if key else None

    def complete(self, messages, tools):
        if self.client is None:
            raise RuntimeError('未配置 DeepSeek API Key')
        message = self.client.chat.completions.create(model=os.getenv('DEEPSEEK_MODEL', 'deepseek-chat'),
            messages=messages, tools=tools, temperature=0.2, max_tokens=1800).choices[0].message
        return message.model_dump(exclude_none=True)
