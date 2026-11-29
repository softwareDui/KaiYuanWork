"""持久化调度配置。未启用实时的病种仍支持手动运行。"""
from utils.db_config import get_db_connection


def install():
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS crawl_settings (
            id INT PRIMARY KEY, realtime BOOL NOT NULL DEFAULT 0,
            daily BOOL NOT NULL DEFAULT 1, minutes INT NOT NULL DEFAULT 10,
            heartbeat DATETIME NULL) ENGINE=InnoDB""")
        cur.execute("INSERT IGNORE INTO crawl_settings(id) VALUES (1)")
        cur.execute("""CREATE TABLE IF NOT EXISTS crawl_schedule (
            code VARCHAR(64) PRIMARY KEY, selected BOOL NOT NULL DEFAULT 0,
            next_due DATETIME NULL, daily_pending BOOL NOT NULL DEFAULT 0,
            resume_page INT NOT NULL DEFAULT 1, last_change DATETIME NULL,
            generation BIGINT NOT NULL DEFAULT 0) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
        cur.execute("""INSERT IGNORE INTO crawl_schedule(code)
                    SELECT code FROM data_sources""")
        cur.execute("""CREATE TABLE IF NOT EXISTS crawl_runs (
            id BIGINT AUTO_INCREMENT PRIMARY KEY, code VARCHAR(64) NOT NULL,
            mode VARCHAR(12) NOT NULL, state VARCHAR(16) NOT NULL,
            started DATETIME NOT NULL, finished DATETIME NULL, page_no INT DEFAULT 0,
            inserted INT DEFAULT 0, updated INT DEFAULT 0, unchanged INT DEFAULT 0,
            failed INT DEFAULT 0, review_count INT DEFAULT 0, message VARCHAR(512),
            KEY by_source(code,id)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
        cur.execute("""CREATE TABLE IF NOT EXISTS crawl_links (
            source_key VARCHAR(80) PRIMARY KEY, review_needed BOOL DEFAULT 0
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
        cur.execute("""CREATE TABLE IF NOT EXISTS crawl_memberships (
            source_key VARCHAR(80), code VARCHAR(64), list_hash CHAR(64),
            last_detail DATETIME, checked_at DATETIME, PRIMARY KEY(source_key,code)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
        # 业务版本快照必须能够容纳完整的病例正文。
        cur.execute("""SELECT TABLE_NAME,CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
            WHERE table_schema=DATABASE() AND table_name IN ('cases','cases_snapshot')
              AND column_name='content'""")
        widths = dict(cur.fetchall())
        if widths.get('cases', 2000) < 2000:
            cur.execute("ALTER TABLE cases MODIFY content VARCHAR(2000)")
        if widths.get('cases_snapshot', 2000) < 2000:
            cur.execute("ALTER TABLE cases_snapshot MODIFY content TEXT")
        from .repository import seed_history
        seed_history(cur)
        conn.commit()


def iso(value):
    return value.isoformat(sep=' ') if value else None


def read_settings():
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("""SELECT realtime,daily,minutes,
            COALESCE(heartbeat >= NOW() - INTERVAL 25 SECOND,0) FROM crawl_settings WHERE id=1""")
        realtime, daily, minutes, online = cur.fetchone()
        cur.execute("""SELECT p.code,p.selected,p.next_due,p.last_change,
            r.mode,r.state,r.page_no,r.inserted,r.updated,r.unchanged,r.failed,
            r.review_count,r.message,
            (SELECT MAX(h.finished) FROM crawl_runs h WHERE h.code=p.code),s.enabled,
            IS_USED_LOCK(SHA2(CONCAT(DATABASE(),':crawl:',p.code),256))
            FROM crawl_schedule p JOIN data_sources s ON s.code=p.code
            LEFT JOIN crawl_runs r ON r.id=(SELECT MAX(h.id) FROM crawl_runs h WHERE h.code=p.code)
            ORDER BY s.id""")
        sources = []
        for row in cur.fetchall():
            code, selected, due, changed, mode, state, page, added, updated, same, failed, reviews, message, finished, enabled, owner = row
            if state == 'running' and owner is None:
                state, message = 'error', '采集进程已退出，可重新执行'
            if state == 'running' and (not enabled or mode == 'realtime' and not (selected and realtime)
                                       or mode == 'daily' and not daily):
                state = 'stopping'
            sources.append(dict(code=code, enabled=bool(enabled), selected=bool(selected), nextDue=iso(due),
                                lastChange=iso(changed), mode=mode, state=state, page=page,
                                inserted=added, updated=updated, unchanged=same, failed=failed,
                                review=reviews, message=message, lastCheck=iso(finished)))
        return dict(realtime=bool(realtime), daily=bool(daily), minutes=minutes,
                    online=bool(online), sources=sources)


def save_settings(body):
    if not isinstance(body, dict):
        raise ValueError('配置必须是对象')
    realtime, daily, minutes, selected = (body.get(k) for k in ('realtime','daily','minutes','selected'))
    if not isinstance(realtime, bool) or not isinstance(daily, bool) or minutes not in (5, 10, 30):
        raise ValueError('请选择有效的开关和检查间隔')
    if not isinstance(selected, list) or not all(isinstance(code, str) for code in selected):
        raise ValueError('病种选择无效')
    selected = set(selected)
    if realtime and not selected:
        raise ValueError('请至少选择一个实时采集病种')
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT realtime,minutes FROM crawl_settings WHERE id=1 FOR UPDATE")
        old_on, old_minutes = cur.fetchone()
        cur.execute("""SELECT s.code,s.enabled,p.selected FROM data_sources s
                    JOIN crawl_schedule p ON p.code=s.code ORDER BY s.id FOR UPDATE""")
        rows = cur.fetchall()
        if selected - {code for code, enabled, _ in rows if enabled}:
            raise ValueError('所选病种已停用或不存在，请刷新后重试')
        for code, _, was_selected in rows:
            wanted = code in selected
            if wanted != bool(was_selected) or bool(old_on) != realtime or old_minutes != minutes:
                cur.execute("""UPDATE crawl_schedule SET selected=%s,
                    next_due=IF(%s,NOW(),NULL),generation=generation+1 WHERE code=%s""",
                    (wanted, wanted and realtime, code))
        if not daily:
            cur.execute("UPDATE crawl_schedule SET daily_pending=0")
        cur.execute("UPDATE crawl_settings SET realtime=%s,daily=%s,minutes=%s WHERE id=1",
                    (realtime,daily,minutes))
        conn.commit()
