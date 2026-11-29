from flask import Blueprint, current_app, jsonify, request

bp = Blueprint("prediction", __name__)


def load_prediction_engine():
    """生产启动时加载一次，预测接口和相似病例报告共享该实例。"""
    try:
        from machine.tree import MedicalAI

        engine = MedicalAI()
        engine.load_model()
        return engine
    except Exception as exc:
        print(f"[System] 疾病预测暂不可用：{exc}")
        return None


@bp.route('/submitModel', methods=['GET', 'POST'])
def submitModel():
    """调用优化后的预测函数，返回更详细的结果"""
    try:
        if request.method == 'POST':
            content = request.json.get('content', '')
            if not content:
                return jsonify({
                    'message': '失败',
                    'code': 400,
                    'data': {'resultData': '症状文本不能为空'}
                })

            # [修改] 1. 检查 AI 引擎是否正常启动
            ai_engine = current_app.extensions["prediction_engine"]
            if ai_engine is None:
                return jsonify({
                    'message': 'AI服务未就绪',
                    'code': 503,
                    'data': {'resultData': '后台 AI 模型未加载，请检查服务器日志'}
                }), 503

            # [修改] 2. 调用 BERT 模型预测
            # ai_engine.predict 返回结构：{'prediction': {...}, 'similar_cases': [...]}
            ai_result = ai_engine.predict(content)

            prediction = ai_result['prediction']
            similar_cases = ai_result['similar_cases']

            return jsonify({
                'message': 'success',
                'code': 200,
                'data': {
                    'resultData': prediction['disease'],
                    # [修复] 之前这里乘了100，前端又乘了100导致变成2080%。现在只传 float，交给前端处理格式。
                    'confidence': float(prediction['confidence']),
                    'advice': prediction['advice'],
                    'similarCases': similar_cases
                }
            })
        else:
            return jsonify({
                'message': '仅支持POST请求',
                'code': 405,
                'data': {'resultData': ''}
            })
    except Exception as e:
        print(f"预测异常：{e}")
        return jsonify({
            'message': '预测失败',
            'code': 500,
            'data': {'resultData': f'错误：{str(e)}'}
        })
