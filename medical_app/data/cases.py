import csv
import io

import pandas as pd
from flask import Blueprint, jsonify, request, send_file
from utils.db_config import get_db_connection
from utils.getPublicData import getAllCasesData
from ..case_fields import TEMPLATE_COLUMNS
from .imports import analyze_import, read_import_dataframe, save_import_batch


bp = Blueprint("cases", __name__)


@bp.route('/tableData', methods=['GET', 'POST'])
def tableData():
    tableDataList = getAllCasesData()
    # 按照原有逻辑，去掉 id，只保留业务字段供表格展示
    resultData = [x[1:] for x in tableDataList]
    # 同时单独返回每条记录的 id，供前端作为真实序号使用
    ids = [x[0] for x in tableDataList]
    return jsonify({
        'message': 'success',
        'code': 200,
        'data': {
            'resultData': resultData,
            'ids': ids
        }
    })


@bp.route('/data/import/template', methods=['GET'])
def download_import_template():
    """下载导入模板（支持 excel / csv），模板列只认固定结构。"""
    file_type = (request.args.get('type') or 'excel').lower()

    try:
        if file_type == 'csv':
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(TEMPLATE_COLUMNS)
            csv_bytes = output.getvalue().encode('utf-8-sig')
            buffer = io.BytesIO(csv_bytes)
            buffer.seek(0)
            return send_file(
                buffer,
                as_attachment=True,
                download_name='cases_import_template.csv',
                mimetype='text/csv'
            )

        # 默认为 Excel 模板
        df = pd.DataFrame(columns=TEMPLATE_COLUMNS)
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='cases_template')
        buffer.seek(0)
        return send_file(
            buffer,
            as_attachment=True,
            download_name='cases_import_template.xlsx',
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
    except Exception as e:
        print("导入模板生成失败：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500


@bp.route('/data/import/precheck', methods=['POST'])
def precheck_import():
    """导入预检：只分析不写库，返回问题行与预计新增/跳过数。"""
    file = request.files.get('file')
    if not file or not file.filename:
        return jsonify({'message': 'error', 'code': 400, 'data': {'error': '未找到上传文件'}}), 400
    try:
        df = read_import_dataframe(file)
        analysis = analyze_import(df)
        counts = analysis['counts']
        return jsonify({
            'message': 'success',
            'code': 200,
            'data': {
                'filename': file.filename,
                'summary': counts,
                'problems': analysis['problems'][:50],
                'problemTotal': len(analysis['problems']),
                'note': '预检不写入数据库；提交导入后实际新增数应与 wouldInsert 一致',
            }
        })
    except ValueError as e:
        return jsonify({'message': 'error', 'code': 400, 'data': {'error': str(e)}}), 400
    except Exception as e:
        print("导入预检失败：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500


@bp.route('/data/import', methods=['POST'])
def import_cases():
    """导入病例数据：自动跳过重复行，并记录本批次的读取/跳过/失败/新增数。"""
    file = request.files.get('file')
    if not file or not file.filename:
        return jsonify({'message': 'error', 'code': 400, 'data': {'error': '未找到上传文件'}}), 400

    filename = file.filename
    try:
        df = read_import_dataframe(file)
        analysis = analyze_import(df)
        result = save_import_batch(filename, analysis)
        return jsonify({'message': 'success', 'code': 200, 'data': result})
    except ValueError as e:
        return jsonify({'message': 'error', 'code': 400, 'data': {'error': str(e)}}), 400
    except Exception as e:
        print("导入病例数据失败：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500


@bp.route('/data/export', methods=['GET'])
def export_cases():
    """导出病例数据，默认 CSV，可通过 format=excel 导出为 Excel，format=json 导出 JSON。"""
    fmt = (request.args.get('format') or 'csv').lower()
    try:
        conn = get_db_connection()
        query = "SELECT id, " + ",".join(TEMPLATE_COLUMNS) + " FROM cases"
        df = pd.read_sql(query, conn)
        conn.close()

        if fmt == 'excel':
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='cases')
            buffer.seek(0)
            return send_file(
                buffer,
                as_attachment=True,
                download_name='cases_export.xlsx',
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )

        if fmt == 'json':
            json_str = df.to_json(orient='records', force_ascii=False)
            buffer = io.BytesIO(json_str.encode('utf-8'))
            buffer.seek(0)
            return send_file(
                buffer,
                as_attachment=True,
                download_name='cases_export.json',
                mimetype='application/json; charset=utf-8'
            )

        # 默认 CSV
        output = io.StringIO()
        df.to_csv(output, index=False)
        csv_bytes = output.getvalue().encode('utf-8-sig')
        buffer = io.BytesIO(csv_bytes)
        buffer.seek(0)
        return send_file(
            buffer,
            as_attachment=True,
            download_name='cases_export.csv',
            mimetype='text/csv'
        )
    except Exception as e:
        print("导出病例数据失败：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500
