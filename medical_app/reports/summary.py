import os

from openai import OpenAI


DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-chat"

deepseek_client = None
if DEEPSEEK_API_KEY:
    try:
        deepseek_client = OpenAI(
            api_key=DEEPSEEK_API_KEY,
            base_url=DEEPSEEK_BASE_URL,
        )
    except Exception as e:
        print("初始化 DeepSeek 客户端失败：", e)
        deepseek_client = None


def build_llm_summary(title, kpi, filters):
    """生成一段智能诊断说明，供 /ai/report 接口与导出报告复用。"""
    kpi_text = "\n".join(
        [f"- {item.get('label')}: {item.get('value')}" for item in (kpi or [])]
    )
    prompt = (
        f"你是一名医疗数据分析师，请根据以下指标与筛选条件，用中文生成一段不超过 200 字的诊断与趋势说明，"
        f"要求专业、客观，避免给出具体用药建议。\n\n"
        f"报告标题：{title}\n\n"
        f"关键指标：\n{kpi_text}\n\n"
        f"筛选条件（JSON）：{filters}\n"
    )

    if not DEEPSEEK_API_KEY or deepseek_client is None:
        return "【Demo】当前未配置 DeepSeek API Key，这里返回的是示例说明：病例总量和高发疾病类型可为管理者提供决策参考，详细分析请在正式环境中查看。"

    try:
        response = deepseek_client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": "你是一名严谨的医疗数据分析专家。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=400,
        )
        if response and response.choices:
            return response.choices[0].message.content.strip()
        return "【Fallback】智能诊断结果为空，请稍后重试。"
    except Exception as e:
        print("DeepSeek 调用失败：", e)
        return "【Fallback】智能诊断生成失败，请稍后重试或检查 DeepSeek 配置。"
