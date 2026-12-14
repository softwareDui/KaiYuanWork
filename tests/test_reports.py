"""按模板生成报告：离线校验 + 可选的集成测试（与 test_course.py 相同的临时库方式）。"""

import base64
import io
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from docx import Document
from medical_app import create_app
from medical_app.common import db
from medical_app.collection import dataset as ds
from medical_app.cases import query
from medical_app.dashboard import service as tcm_dashboard
from medical_app.reports import composer

def _png(width=4, height=4):
    import struct
    import zlib

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + b"\xff\xff\xff" * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


PNG = "data:image/png;base64," + base64.b64encode(_png()).decode()

FAKE_REPORT = {
    "versionId": 2,
    "versionTime": "2026-12-07T10:00:00",
    "generatedAt": "2026-12-07 10:05",
    "scope": "全部医案",
    "total": 2000,
    "note": "口径说明",
    "reportNo": "TCM-V2-TEST",
    "top": {"syndrome": "气虚证", "formula": "四君子汤", "herb": "甘草", "symptom": "咳嗽"},
    "coverage": [{"key": "age", "name": "年龄", "count": 1979, "share": 0.99}],
    "summary": {"abstract": "摘要文字", "findings": ["证型以「气虚证」最多"], "conclusions": ["结论一"]},
    "paper": {
        "abstract": {"objective": "目的文字", "methods": "方法文字", "results": "摘要文字", "conclusion": "结论文字"},
        "keywords": ["中医医案", "描述性研究"],
        "introduction": ["引言一"],
        "methods": [{"h": "资料来源", "p": ["来源说明"]}],
        "baselineText": "一般资料文字",
        "discussion": [{"h": "主要发现", "p": ["讨论一"]}],
        "conclusion": "结论一",
        "references": ["文献一"],
    },
    "baseline": {
        "header": ["项目", "合计（n=2000）"],
        "rows": [{"label": "年龄（岁，x̄±s）", "cells": ["45.1±19.9"], "stat": "", "p": ""}],
        "meta": {"stratified": False},
        "unknownSex": 0,
    },
    "blocks": [
        {"id": "t", "type": "text", "data": None},
        {"id": "k", "type": "kpi", "data": {"total": 2000, "items": [{"key": "age", "name": "年龄", "count": 1979, "share": 0.99}]}},
        {"id": "r", "type": "ranking", "data": {"label": "证型", "dimension": "syndrome", "total": 2000, "valid": 1124, "distinct": 280,
          "rows": [{"name": "气虚证", "value": "气虚证", "count": 10, "share": 0.005, "ci": [0.003, 0.009]}]},
         "analysis": {"lead": "自动导语", "takeaway": "自动要点", "headline": "证型以「气虚证」最多"}},
        {"id": "c", "type": "change", "data": {"unavailable": "需要选择对比的起始版本"}},
    ],
}
FAKE_SPEC = {
    "versionId": 2,
    "title": "测试报告",
    "blocks": [
        {"id": "t", "type": "text", "title": "概述", "content": "原文"},
        {"id": "k", "type": "kpi", "title": "指标"},
        {"id": "r", "type": "ranking", "title": "证型排行", "dimension": "syndrome"},
        {"id": "c", "type": "change", "title": "变化", "dimension": "syndrome"},
    ],
}


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app(initialize=False).test_client()

    def test_block_validation_before_database(self):
        for blocks in (None, [], [{"id": "x", "type": "unknown"}], [{"type": "text"}], [{"id": "x", "type": "text"}] * 31):
            res = self.client.post("/reports/template/generate", json={"blocks": blocks})
            self.assertEqual(res.status_code, 400, blocks)

    def test_docx_uses_edited_text_and_images(self):
        data = dict(FAKE_SPEC, texts={"t": "修改后的段落", "lead:r": "改写的导语"}, charts={"r": PNG})
        doc = Document(composer.write_docx(data, FAKE_REPORT))
        text = "\n".join(p.text for p in doc.paragraphs)
        cells = "\n".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
        self.assertIn("测试报告", text)
        self.assertIn("修改后的段落", text)
        self.assertIn("改写的导语", text)
        self.assertNotIn("自动导语", text)
        self.assertNotIn("原文", text)
        self.assertIn("一般资料文字", text)
        self.assertIn("表 1　研究对象一般特征", text)
        self.assertIn("摘要文字", text)
        self.assertIn("4　讨论", text)
        self.assertIn("[1] 文献一", text)
        self.assertIn("目的文字", text)
        self.assertIn("需要选择对比的起始版本", text)
        self.assertIn("图 1", text)
        self.assertEqual(len(doc.inline_shapes), 1)

    def test_docx_rejects_bad_images(self):
        for bad in ("data:image/jpeg;base64,AAAA", "data:image/png;base64,@@@", "data:image/png;base64," + base64.b64encode(b"notpng").decode()):
            with self.assertRaises(Exception):
                composer.write_docx(dict(FAKE_SPEC, charts={"r": bad}), FAKE_REPORT)


@unittest.skipUnless(os.getenv("TCM_DB_TEST") == "1", "需要本机 MySQL 管理账号和完整数据包")
class TemplateIntegration(unittest.TestCase):
    def setUp(self):
        from dotenv import load_dotenv

        load_dotenv(db.ROOT / ".env")
        name = "medical_tcm_test_" + uuid4().hex
        self.enterContext(
            patch.dict(
                os.environ,
                {"TCM_DB_NAME": name, "TCM_DB_USER": os.environ["DB_USER"], "TCM_DB_PASSWORD": os.environ["DB_PASSWORD"]},
            )
        )
        with db.connect(setup=True) as c, c.cursor() as q:
            q.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4")

        def cleanup():
            with db.connect(setup=True) as c, c.cursor() as q:
                q.execute(f"DROP DATABASE `{name}`")
            for f in (query.counts, query.totals, tcm_dashboard.aggregate):
                f.cache_clear()

        self.addCleanup(cleanup)
        self.client = create_app().test_client()

    def post(self, url, payload):
        res = self.client.post(url, json=payload)
        self.assertEqual(res.status_code, 200, res.json)
        return res.json["data"]

    def test_template_report_matches_baseline(self):
        ds.collect("manual", str(uuid4()), count=1000)  # 固定批次，确保报告的基准统计可复现
        blocks = [
            {"id": "k", "type": "kpi", "fields": ["age", "syndrome", "formula", "western"]},
            {"id": "s", "type": "ranking", "dimension": "sex"},
            {"id": "c", "type": "compare", "dimension": "syndrome", "groupA": {"name": "女", "filters": {"sex": "女"}}, "groupB": {"name": "男", "filters": {"sex": "男"}}},
            {"id": "g", "type": "change", "dimension": "syndrome", "afterVersionId": 1},
            {"id": "t", "type": "trend"},
            {"id": "x", "type": "change", "dimension": "herb"},
        ]
        data = self.post("/reports/template/generate", {"versionId": 2, "blocks": blocks})
        by = {b["id"]: b["data"] for b in data["blocks"]}
        self.assertEqual(data["total"], 2000)
        kpi = {i["key"]: i["count"] for i in by["k"]["items"]}
        self.assertEqual((kpi["age"], kpi["syndrome"], kpi["formula"], kpi["western"]), (1979, 1124, 1411, 101))
        self.assertEqual([(r["name"], r["count"]) for r in by["s"]["rows"]][:2], [("女", 1227), ("男", 773)])
        self.assertEqual((by["c"]["a"]["total"], by["c"]["b"]["total"]), (1227, 773))
        self.assertEqual((by["g"]["before"], by["g"]["after"], by["g"]["added"]), (1000, 2000, 1000))
        self.assertEqual([p["total"] for p in by["t"]["points"]], [1000, 2000])
        self.assertIn("unavailable", by["x"])

        female = self.post("/reports/template/generate", {"versionId": 2, "filters": {"sex": "女"}, "blocks": blocks[3:5]})
        by = {b["id"]: b["data"] for b in female["blocks"]}
        self.assertEqual((by["g"]["added"], by["g"]["after"]), (597, 1227))
        self.assertEqual([p["added"] for p in by["t"]["points"]], [630, 597])

        res = self.client.post(
            "/reports/template/export",
            json={"versionId": 2, "blocks": blocks, "title": "集成测试", "charts": {"c": PNG}},
        )
        self.assertEqual(res.status_code, 200)
        doc = Document(io.BytesIO(res.data))
        self.assertIn("集成测试", doc.paragraphs[0].text)
        self.assertEqual(len(doc.inline_shapes), 1)
        self.assertEqual(self.client.post("/reports/template/export", json={"blocks": blocks}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
