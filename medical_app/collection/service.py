"""手动、实时和每日任务的共同执行入口。每个病种在所有进程间互斥。"""
from collections import Counter

from utils.db_config import get_db_connection
from medical_app.data.snapshots import create_version_with_snapshot
from medical_app.tracking.recorder import (
    create_operation,
    record_case_events,
    update_operation_counts,
)
from .haodf import HaodfSource
from .repository import fetch_details, save_case_tracked


class Unavailable(ValueError):
    pass


LOCK_SQL = "SHA2(CONCAT(DATABASE(),':crawl:',%s),256)"


def policy(cur, code):
    cur.execute("""SELECT s.enabled,c.realtime,c.daily,p.selected,p.generation,
        p.next_due<=NOW(),p.daily_pending,c.minutes,p.resume_page
        FROM data_sources s JOIN crawl_schedule p USING(code) CROSS JOIN crawl_settings c
        WHERE s.code=%s AND c.id=1""",(code,))
    row = cur.fetchone()
    if not row:
        raise Unavailable('数据源不存在')
    return row


def allowed(row, mode):
    enabled, realtime, daily, selected = row[:4]
    return enabled and (mode == 'manual' or mode == 'realtime' and realtime and selected
                        or mode == 'daily' and daily)


def run(code, mode, pages, source_factory=HaodfSource):
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT GET_LOCK("+LOCK_SQL+",0)",(code,))
        if cur.fetchone()[0] != 1:
            raise Unavailable('此病种已有采集任务')
        # 独占连接关闭即释放命名锁。每次读策略都应能看到其他连接已提交的配置。
        cur.execute("SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED")
        state = policy(cur,code)
        if not allowed(state, mode):
            raise Unavailable('数据源或采集模式已停用')
        if mode == 'realtime' and not state[5] or mode == 'daily' and not state[6]:
            raise Unavailable('本次计划已由其他任务处理')
        cur.execute("""UPDATE crawl_runs SET state='error',finished=NOW(),message='先前采集进程已退出'
                    WHERE code=%s AND state='running'""",(code,))
        cur.execute("INSERT INTO crawl_runs(code,mode,state,started) VALUES(%s,%s,'running',NOW())",
                    (code,mode))
        run_id = cur.lastrowid
        op_id = create_operation(
            cur,
            op_type='crawl',
            trigger_mode=mode,
            source_code=code,
            target_disease=code,
            crawl_run_id=run_id,
            operator='爬虫采集',
        )
        cur.execute("UPDATE data_sources SET status='running',last_run_at=NOW() WHERE code=%s",(code,))
        conn.commit()
        source = None
        totals = Counter()
        outcome, message = 'success', ''
        try:
            source = source_factory()
            start = max(2, state[8] - 1)
            page_numbers = [1, *range(start,start+pages-1)] if mode == 'realtime' else range(1,pages+1)
            for page in page_numbers:
                now = policy(cur,code)
                if not allowed(now, mode) or (mode == 'realtime' and now[4] != state[4]):
                    outcome = 'stopped'
                    break
                cur.execute("UPDATE crawl_runs SET page_no=%s WHERE id=%s",(page,run_id))
                conn.commit()
                listing = source.listing(code,page)
                prepared = fetch_details(source,conn,code,listing,revisit=(mode=="realtime" and page==1 and bool(listing)))
                conn.commit()
                # 按页串行提交身份映射、数据版本、批次计数与变更明细。网络访问在事务外。
                cur.execute("SELECT id FROM crawl_settings WHERE id=1 FOR UPDATE")
                cur.fetchone()
                counts = Counter()
                events = []
                for item in prepared:
                    status, event = save_case_tracked(cur, code, *item)
                    counts[status] += 1
                    if event is not None:
                        events.append(event)
                changed = counts['inserted'] + counts['updated']
                update_operation_counts(
                    cur,
                    op_id,
                    checked_delta=len(prepared),
                    unchanged_delta=counts['unchanged'],
                    inserted_delta=counts['inserted'],
                    updated_delta=counts['updated'],
                )
                if changed:
                    version_id = create_version_with_snapshot(
                        conn,
                        'crawl',
                        f'{code}采集批次 {run_id} 第 {page} 页：新增 {counts["inserted"]}，更新 {counts["updated"]}',
                        operator='爬虫采集',
                        delta_records=counts['inserted'],
                        operation_id=op_id,
                        page_no=page,
                        checked_count=len(prepared),
                        unchanged_count=counts['unchanged'],
                        inserted_count=counts['inserted'],
                        updated_count=counts['updated'],
                        snapshot_schema_ver=2,
                    )
                    record_case_events(cur, version_id, op_id, events)
                    cur.execute("UPDATE crawl_schedule SET last_change=NOW() WHERE code=%s",(code,))
                cur.execute("""UPDATE crawl_runs SET inserted=inserted+%s,updated=updated+%s,
                    unchanged=unchanged+%s,failed=failed+%s,review_count=review_count+%s WHERE id=%s""",
                    (*[counts[k] for k in ('inserted','updated','unchanged','failed','review_count')],run_id))
                if mode == 'realtime' and page > 1:
                    cur.execute("UPDATE crawl_schedule SET resume_page=%s WHERE code=%s",
                                (page+1 if counts['inserted'] and listing else 2,code))
                conn.commit()
                totals.update(counts)
                if not listing:
                    break
        except Exception as exc:
            conn.rollback()
            outcome, message = 'error', str(exc)[:450]
            totals['failed'] += 1
            cur.execute("UPDATE crawl_runs SET failed=failed+1 WHERE id=%s",(run_id,))
        finally:
            if source is not None:
                source.close()
        if not message:
            message = (f'新增 {totals["inserted"]}，更新 {totals["updated"]}，未变 {totals["unchanged"]}，'
                       f'待核对 {totals["review_count"]}，失败 {totals["failed"]}')
        cur.execute("""UPDATE crawl_runs SET state=%s,finished=NOW(),message=%s WHERE id=%s""",
                    (outcome,message,run_id))
        cur.execute("""UPDATE data_sources SET status=%s,last_delta=%s,last_message=%s,
            last_success_at=IF(%s,NOW(),last_success_at) WHERE code=%s""",
            (outcome,totals['inserted'],message,outcome=='success',code))
        if mode in ('realtime','daily'):
            cur.execute("""UPDATE crawl_schedule SET next_due=IF(selected AND generation=%s AND
                next_due IS NOT NULL,DATE_ADD(NOW(),INTERVAL %s MINUTE),next_due),
                daily_pending=IF(%s,0,daily_pending) WHERE code=%s""", (state[4],state[7],mode=="daily",code))
        conn.commit()
        return dict(code=code,success=outcome=='success',delta=totals['inserted'],
                    updated=totals['updated'],state=outcome,message=message,
                    error=message if outcome=='error' else '',runId=run_id)
