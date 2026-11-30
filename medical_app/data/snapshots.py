from datetime import datetime


def create_version_with_snapshot(
    conn,
    action,
    description,
    operator='系统',
    name='病例事实表',
    delta_records=0,
    operation_id=None,
    page_no=None,
    checked_count=0,
    unchanged_count=0,
    inserted_count=0,
    updated_count=0,
    removed_count=0,
    snapshot_schema_ver=2,
):
    """在已有事务中创建版本记录并写入当前 cases 表的整表快照。"""
    with conn.cursor() as cursor:
        # 当前病例总数
        cursor.execute("SELECT COUNT(*) FROM cases")
        total_records = cursor.fetchone()[0] or 0

        version_code = datetime.now().strftime("%Y%m%d%H%M%S")

        cursor.execute(
            """
            INSERT INTO data_versions
              (name, version_code, operator, action, description, total_records, delta_records,
               operation_id, page_no, checked_count, unchanged_count, inserted_count, updated_count,
               removed_count, snapshot_schema_ver, created_at)
            VALUES
              (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
            """,
            (
                name,
                version_code,
                operator,
                action,
                description,
                int(total_records),
                int(delta_records),
                operation_id,
                page_no,
                int(checked_count),
                int(unchanged_count),
                int(inserted_count),
                int(updated_count),
                int(removed_count),
                int(snapshot_schema_ver),
            ),
        )
        version_id = cursor.lastrowid

        # 写入 cases 快照（含追踪标识与 v2 统计字段）
        cursor.execute(
            """
            INSERT INTO cases_snapshot (
              version_id, case_id, case_uid, type, gender, age, time, content,
              docName, docHospital, department, detailUrl,
              height, weight, illDuration, allergy,
              published_at, year_known, crawled_at, source, is_mock, content_hash
            )
            SELECT
              %s, id, case_uid, type, gender, age, time, content,
              docName, docHospital, department, detailUrl,
              height, weight, illDuration, allergy,
              published_at, year_known, crawled_at, source, is_mock, content_hash
            FROM cases
            """,
            (version_id,),
        )

        return version_id
