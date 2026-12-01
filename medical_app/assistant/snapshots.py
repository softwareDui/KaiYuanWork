"""在同一个数据库读事务中解析版本并读取快照。"""
from utils.db_config import get_db_connection
from utils.stats import CASE_COLUMNS, _fmt_date
from medical_app.tracking.engine import _load_versions
from .contracts import AnalysisError, integer


class SnapshotRepository:
    def versions(self):
        with get_db_connection() as conn, conn.cursor() as cursor:
            return _load_versions(cursor)

    @staticmethod
    def _rows(cursor, version_id):
        columns = ['case_id AS id' if name == 'id' else name for name in CASE_COLUMNS]
        cursor.execute(f"SELECT {','.join(columns)} FROM cases_snapshot WHERE version_id=%s ORDER BY id", (version_id,))
        return [{key: _fmt_date(value) if key in ('published_at', 'crawled_at') else value
                 for key, value in zip(CASE_COLUMNS, row)} for row in cursor.fetchall()]

    def load(self, version_id=None):
        with get_db_connection() as conn, conn.cursor() as cursor:
            versions = _load_versions(cursor)
            if not versions:
                raise AnalysisError('VERSION_NOT_FOUND', '尚无数据基线版本', 404)
            version_id = versions[-1]['id'] if version_id is None else integer(version_id, 'versionId')
            ids = [v['id'] for v in versions]
            if version_id not in ids:
                raise AnalysisError('VERSION_NOT_FOUND', '指定版本不存在', 404)
            index = ids.index(version_id)
            previous = ids[index - 1] if index else None
            return {'versionId': version_id, 'latestVersionId': ids[-1],
                    'versionMeta': versions[index],
                    'previousVersionMeta': versions[index - 1] if index else None,
                    'previousVersionId': previous, 'rows': self._rows(cursor, version_id),
                    'previousRows': self._rows(cursor, previous) if previous else None}
