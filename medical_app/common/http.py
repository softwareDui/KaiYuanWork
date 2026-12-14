from flask import jsonify, request
from werkzeug.exceptions import BadRequest


def body():
    value = request.get_json()
    # 接口按字段名取值，提前拒绝数组和标量，统一返回请求格式错误。
    if not isinstance(value, dict):
        raise BadRequest("请求应为对象")
    return value


def ok(data):
    return jsonify(code=200, data=data)
