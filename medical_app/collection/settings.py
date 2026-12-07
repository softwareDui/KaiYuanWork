"""持久化调度配置。未启用实时的病种仍支持手动运行。"""
from utils.db_config import get_db_connection


def install():
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("INSERT IGNORE INTO crawl_settings(id) VALUES (1)")
        cur.execute("""INSERT IGNORE INTO crawl_schedule(code)
                    SELECT code FROM data_sources""")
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
