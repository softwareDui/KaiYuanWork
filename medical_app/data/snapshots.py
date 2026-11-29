from datetime import datetime


def create_version_with_snapshot(conn, action, description, operator='系统', name='病例事实表', delta_records=0):
    """在已有事务中创建版本记录并写入当前 cases 表的整表快照。"""
    with conn.cursor() as cursor:
        # 当前病例总数
        cursor.execute("SELECT COUNT(*) FROM cases")
        total_records = cursor.fetchone()[0] or 0

        version_code = datetime.now().strftime("%Y%m%d%H%M%S")

        cursor.execute(
            """
            INSERT INTO data_versions
              (name, version_code, operator, action, description, total_records, delta_records, created_at)
            VALUES
              (%s, %s, %s, %s, %s, %s, %s, NOW())
            """,
            (name, version_code, operator, action, description, int(total_records), int(delta_records))
        )
        version_id = cursor.lastrowid

        # 写入 cases 快照
        cursor.execute(
            """
            INSERT INTO cases_snapshot (
              version_id, case_id, type, gender, age, time, content,
              docName, docHospital, department, detailUrl,
              height, weight, illDuration, allergy
            )
            SELECT
              %s, id, type, gender, age, time, content,
              docName, docHospital, department, detailUrl,
              height, weight, illDuration, allergy
            FROM cases
            """,
            (version_id,)
        )

        return version_id
