"""按任务选择预测策略，延迟加载神经网络依赖。"""
from threading import Lock

from werkzeug.exceptions import BadRequest, ServiceUnavailable

from medical_app.prediction.models import seven_models
from medical_app.prediction.disease import predict_disease

# 七证模型安装与推理互斥，疾病分类使用独立的模型缓存和锁。
syndrome_lock = Lock()


def install_model(files, name):
    with syndrome_lock:
        return seven_models.install(files, name)


class DiseasePrediction:
    """适配旧客户端。未指定任务时仍按疾病分类处理。"""

    def predict(self, payload):
        text = payload.get("content")
        if not isinstance(text, str) or not 4 <= len(text.strip()) <= 2000:
            raise BadRequest("请填写 4 至 2000 字的病情描述")
        # 旧版疾病任务把病情描述交给疾病分类器，沿用原有返回格式。
        return predict_disease(text)


class SyndromePrediction:
    """校验七证范围和模型编号，禁止请求直接指定磁盘路径。"""

    def predict(self, payload):
        from .text import clean
        from .syndrome import predict_syndrome

        text = payload.get("content")
        if not isinstance(text, str) or len(text) > 2000 or len(clean(text)) < 2:
            raise BadRequest("请填写至少两个字的症状描述")
        if payload.get("scope", "all") != "all":
            raise BadRequest("当前仅支持七种高频证型")
        # task 已经选定七证任务，modelId 只决定用哪套七证模型计算。
        model_id = payload.get("modelId", seven_models.DEFAULT)
        seven_models.resolve(model_id)
        with syndrome_lock:
            try:
                return predict_syndrome(text, model_id)
            except FileNotFoundError as exc:
                raise ServiceUnavailable("本机缺少七证预测模型文件") from exc


# 策略实例不保存用户输入。新增任务只需实现 predict 并登记，路由无需修改。
STRATEGIES = {"disease": DiseasePrediction(), "syndrome": SyndromePrediction()}


def predict_task(payload):
    task = payload.get("task")
    strategy = STRATEGIES.get(task) if isinstance(task, str) else None
    # 两个策略提供相同的 predict 入口，省略或未识别任务时兼容旧版疾病分类。
    return (strategy or STRATEGIES["disease"]).predict(payload)
