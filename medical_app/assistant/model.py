"""DeepSeek 外部服务适配。"""
import os
import threading

from .contracts import AnalysisError
from dotenv import dotenv_values
from openai import OpenAI
from medical_app.common.paths import ROOT


class DeepSeekModel:
    """适配器将供应商的流式分片合并为服务层需要的正文和工具调用。"""
    def __init__(self):
        key = (os.getenv('DEEPSEEK_API_KEY') or dotenv_values(ROOT / '.env').get('DEEPSEEK_API_KEY') or '').strip()
        self.client = OpenAI(api_key=key, base_url='https://api.deepseek.com', timeout=35, max_retries=0) if key else None

    @staticmethod
    def _merge_call(calls, fragment):
        # 一次响应可交错返回多个工具的参数片段，按 index 拼接后再交给执行器。
        call = calls.setdefault(fragment.index, {
            "id": "", "type": "function", "function": {"name": "", "arguments": ""}
        })
        call["id"] += fragment.id or ""
        if fragment.function:
            call["function"]["name"] += fragment.function.name or ""
            # 参数可能跨多个分片，必须拼接完整后才能按 JSON 解析。
            call["function"]["arguments"] += fragment.function.arguments or ""

    def stream_complete(self, messages, tools, on_text, active):
        if self.client is None:
            raise RuntimeError("未配置 DeepSeek API Key")
        content = ""
        calls = {}
        done = threading.Event()
        stream = self.client.chat.completions.create(
            model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"), messages=messages,
            tools=tools, temperature=0.2, max_tokens=1800, stream=True
        )

        def watch():
            # 若上游长时间没有返回分片，仍要能响应用户取消。
            while not done.wait(.5):
                try:
                    if active():
                        continue
                except Exception:
                    pass
                stream.close()
                return

        threading.Thread(target=watch, daemon=True).start()
        try:
            with stream:
                for chunk in stream:
                    # 在收到分片时再次检查取消状态，避免把已停止的回答继续发给页面。
                    if not active():
                        raise AnalysisError("REQUEST_CANCELLED", "已停止生成", 409)
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta
                    if delta.content:
                        content += delta.content
                        if not calls:
                            on_text(content)
                    for fragment in delta.tool_calls or []:
                        self._merge_call(calls, fragment)
        finally:
            done.set()
        if not active():
            raise AnalysisError("REQUEST_CANCELLED", "已停止生成", 409)
        # 把供应商返回的分片转成统一消息，上层据此选择展示正文或执行工具。
        result = {"role": "assistant", "content": content or None}
        if calls:
            result["tool_calls"] = [calls[i] for i in sorted(calls)]
        return result
