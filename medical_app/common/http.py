from flask import jsonify, request
from werkzeug.exceptions import BadRequest


def body():
    value = request.get_json()
    if not isinstance(value, dict):
        raise BadRequest("请求应为对象")
    return value


def ok(data):
    return jsonify(code=200, data=data)
