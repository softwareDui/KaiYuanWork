from utils.db_config import get_db_connection


def ensure_data_management_tables(disease_types):
    """初始化数据管理相关表，并预置爬虫数据源配置。"""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # data_sources：数据源（爬虫）管理
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS data_sources (
              id INT NOT NULL AUTO_INCREMENT,
              code VARCHAR(64) NOT NULL,
              name VARCHAR(255) NOT NULL,
              disease VARCHAR(255) NOT NULL,
              type VARCHAR(50) NOT NULL DEFAULT '爬虫',
              description VARCHAR(512) DEFAULT NULL,
              enabled TINYINT(1) NOT NULL DEFAULT 1,
              status VARCHAR(50) NOT NULL DEFAULT 'idle',
              last_run_at DATETIME DEFAULT NULL,
              last_success_at DATETIME DEFAULT NULL,
              last_delta INT DEFAULT 0,
              total_records INT DEFAULT 0,
              last_message VARCHAR(1024) DEFAULT NULL,
              PRIMARY KEY (id),
              UNIQUE KEY uk_code (code)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
        )

        # data_versions：数据版本记录
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS data_versions (
              id INT NOT NULL AUTO_INCREMENT,
              name VARCHAR(255) NOT NULL,
              version_code VARCHAR(64) NOT NULL,
              operator VARCHAR(255) DEFAULT '系统',
              action VARCHAR(64) NOT NULL,
              description VARCHAR(1024) DEFAULT NULL,
              created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
              total_records INT DEFAULT 0,
              delta_records INT DEFAULT 0,
              PRIMARY KEY (id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
        )

        # cases_snapshot：cases 表快照（用于版本回滚）
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS cases_snapshot (
              id INT NOT NULL AUTO_INCREMENT,
              version_id INT NOT NULL,
              case_id INT DEFAULT NULL,
              type VARCHAR(255) DEFAULT NULL,
              gender VARCHAR(255) DEFAULT NULL,
              age VARCHAR(255) DEFAULT NULL,
              time VARCHAR(255) DEFAULT NULL,
              content VARCHAR(255) DEFAULT NULL,
              docName VARCHAR(255) DEFAULT NULL,
              docHospital VARCHAR(255) DEFAULT NULL,
              department VARCHAR(255) DEFAULT NULL,
              detailUrl VARCHAR(2555) DEFAULT NULL,
              height VARCHAR(255) DEFAULT NULL,
              weight VARCHAR(255) DEFAULT NULL,
              illDuration VARCHAR(255) DEFAULT NULL,
              allergy VARCHAR(255) DEFAULT NULL,
              PRIMARY KEY (id),
              KEY idx_version_id (version_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
        )

        # 预置爬虫数据源（从 disease_types 列表生成）
        if disease_types:
            for disease in disease_types:
                code = disease  # 直接使用中文疾病名作为唯一编码
                name = f"{disease}病例爬虫"
                desc = f"自动抓取{disease}相关病例数据"
                cursor.execute(
                    """
                    INSERT INTO data_sources (code, name, disease, type, description, enabled, status)
                    VALUES (%s, %s, %s, %s, %s, 1, 'idle')
                    ON DUPLICATE KEY UPDATE
                      name = VALUES(name),
                      disease = VALUES(disease),
                      description = VALUES(description)
                    """,
                    (code, name, disease, '爬虫', desc)
                )

        conn.commit()

        from medical_app.tracking.schema import ensure_tracking_schema
        ensure_tracking_schema(conn)
    except Exception as e:
        print(f"[System] 初始化数据管理表失败: {e}")
        if conn:
            conn.rollback()
    finally:
        try:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
        except Exception:
            pass
