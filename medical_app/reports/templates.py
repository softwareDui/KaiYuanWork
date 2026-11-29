import json

from flask import Blueprint, jsonify, request
from utils.db_config import get_db_connection
from .template_store import get_report_templates

bp = Blueprint("templates", __name__)


@bp.route('/templates', methods=['GET'])
def get_templates():
    templates = get_report_templates()

    return jsonify({
        'message': 'success',
        'code': 200,
        'data': templates
    })


@bp.route('/templates/save', methods=['POST'])
def save_template():
    """新建或更新报告模板（统计类），支持前端传入完整 blocks / versions 结构进行持久化。"""
    data = request.get_json(force=True) or {}

    template_id = data.get('id') or data.get('templateId')
    if not template_id:
        return jsonify({'message': 'error', 'code': 400, 'data': {'error': '缺少模板 id'}}), 400

    name = data.get('name') or '未命名模板'
    tpl_type = data.get('type') or '统计类'
    scene = data.get('scene') or ''
    status = data.get('status') or 'draft'
    version = data.get('version') or '1.0'
    blocks = data.get('blocks') or []
    versions = data.get('versions') or []

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        blocks_json = json.dumps(blocks, ensure_ascii=False)
        versions_json = json.dumps(versions, ensure_ascii=False)

        cursor.execute(
            """
            INSERT INTO report_templates
              (id, name, type, scene, status, version, blocks_json, versions_json)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
              name = VALUES(name),
              type = VALUES(type),
              scene = VALUES(scene),
              status = VALUES(status),
              version = VALUES(version),
              blocks_json = VALUES(blocks_json),
              versions_json = VALUES(versions_json)
            """,
            (template_id, name, tpl_type, scene, status, version, blocks_json, versions_json),
        )
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        print("保存报告模板失败：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    # 返回最新的该模板数据
    templates = get_report_templates()
    tpl = None
    for item in templates:
        if item.get('id') == template_id:
            tpl = item
            break

    return jsonify({'message': 'success', 'code': 200, 'data': tpl or {}})


@bp.route('/templates/<template_id>/offline', methods=['POST'])
def offline_template(template_id):
    """将指定模板状态置为 offline（下架）。"""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE report_templates SET status='offline' WHERE id=%s",
            (template_id,),
        )
        if cursor.rowcount == 0:
            return jsonify({'message': 'not_found', 'code': 404, 'data': {}}), 404
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        print("下架报告模板失败：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    templates = get_report_templates()
    tpl = None
    for item in templates:
        if item.get('id') == template_id:
            tpl = item
            break

    return jsonify({'message': 'success', 'code': 200, 'data': tpl or {}})


@bp.route('/templates/<template_id>', methods=['DELETE'])
def delete_template(template_id):
    """物理删除指定模板记录。"""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM report_templates WHERE id=%s", (template_id,))
        if cursor.rowcount == 0:
            return jsonify({'message': 'not_found', 'code': 404, 'data': {}}), 404
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        print("删除报告模板失败：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    return jsonify({'message': 'success', 'code': 200, 'data': {}})


@bp.route('/templates/<template_id>/publish', methods=['POST'])
def publish_template(template_id):
    """将指定模板状态置为 published。"""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE report_templates SET status='published' WHERE id=%s",
            (template_id,),
        )
        if cursor.rowcount == 0:
            return jsonify({'message': 'not_found', 'code': 404, 'data': {}}), 404
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        print("发布报告模板失败：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    templates = get_report_templates()
    tpl = None
    for item in templates:
        if item.get('id') == template_id:
            tpl = item
            break

    return jsonify({'message': 'success', 'code': 200, 'data': tpl or {}})
