"""独立调度进程的任务；HTTP 手动采集可独立于该进程工作。"""
from utils.db_config import get_db_connection
from .service import LOCK_SQL, Unavailable, run


def heartbeat():
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("UPDATE crawl_settings SET heartbeat=NOW() WHERE id=1")
        cur.execute("""UPDATE crawl_runs r JOIN data_sources s ON s.code=r.code
            SET r.state='error',r.finished=NOW(),r.message='采集进程已退出',s.status='error'
            WHERE r.state='running' AND IS_USED_LOCK("""+LOCK_SQL.replace('%s','r.code')+""") IS NULL""")
        conn.commit()


def schedule_daily():
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("""UPDATE crawl_schedule p JOIN data_sources s USING(code)
            CROSS JOIN crawl_settings c SET p.daily_pending=1
            WHERE s.enabled=1 AND c.id=1 AND c.daily=1""")
        conn.commit()


def dispatch_due():
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("""SELECT s.code,IF(c.daily AND p.daily_pending,'daily','realtime')
            FROM data_sources s JOIN crawl_schedule p USING(code) CROSS JOIN crawl_settings c
            WHERE s.enabled AND ((c.daily AND p.daily_pending) OR
                (c.realtime AND p.selected AND p.next_due<=NOW()))
            ORDER BY p.daily_pending DESC,p.next_due,s.id""")
        due = cur.fetchall()
    for code, mode in due:
        try:
            run(code,mode,10 if mode=='daily' else 3)
        except Unavailable:
            continue
