"""版本和医案详情用例。"""
import json

from werkzeug.exceptions import BadRequest, NotFound

from medical_app.collection import dataset
from . import query, repository


def versions():
    return [
        {**dataset.batch_info(row), "method": row["method"], "sourceCode": row["source_code"]}
        for row in repository.batches()
    ]


def detail(uid, version_id):
    try:
        version = query.version(int(version_id))
    except ValueError:
        raise BadRequest("版本无效")
    # 明细必须在指定版本可见，不能因当前库里已有这条记录就直接返回。
    row = repository.find(uid, version)
    if not row:
        raise NotFound("该版本中没有此医案")
    raw = json.loads(row["raw_record"])
    return dict(
        query.record(row),
        presentIllness=query.redact(raw["present_illness"]),
        tcmDiagnosis=query.redact(raw["tcm_diagnosis"]),
    )
