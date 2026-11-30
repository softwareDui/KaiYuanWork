"""病例身份、栏目关联与按页事务。调用方在同一事务提交批次进度。"""
from datetime import datetime

from medical_app.tracking.recorder import extract_stat_payload
from scripts.migrate_v2 import content_hash
from .haodf import canonical, fingerprint, identity

FIELDS = ('gender', 'age', 'time', 'content', 'docName', 'docHospital', 'department')


def seed_history(cur):
    cur.execute("""SELECT detailUrl,type FROM cases WHERE is_mock=0 AND detailUrl IS NOT NULL""")
    memberships = []
    occurrences = {}
    for url, code in cur.fetchall():
        key = identity(url)
        if key and code:
            occurrences[key] = occurrences.get(key, 0) + 1
            memberships.append((key, code))
    if occurrences:
        cur.executemany("INSERT IGNORE INTO crawl_links(source_key,review_needed) VALUES (%s,%s)",
                        [(key, count > 1) for key, count in occurrences.items()])
        cur.executemany("INSERT IGNORE INTO crawl_memberships(source_key,code) VALUES (%s,%s)", memberships)


def fetch_details(source, conn, code, listing, revisit=False):
    """列表有变化或距上次详情检查超过一天时才获取详情。"""
    work = []
    with conn.cursor() as cur:
        for key, fields in listing:
            digest = fingerprint(fields)
            cur.execute("""SELECT list_hash, last_detail > NOW() - INTERVAL 1 DAY
                        FROM crawl_memberships WHERE source_key=%s AND code=%s""", (key, code))
            prior = cur.fetchone()
            needs_detail = not prior or prior[0] != digest or not prior[1]
            work.append((key, fields, digest, needs_detail))
        if revisit:
            cur.execute("""SELECT m.source_key,m.list_hash FROM crawl_memberships m
                JOIN crawl_links l USING(source_key) WHERE m.code=%s AND NOT l.review_needed
                AND (checked_at IS NULL OR checked_at < NOW() - INTERVAL 1 DAY)
                ORDER BY checked_at,source_key LIMIT 3""",(code,))
            present = {key for key, _ in listing}
            historical = [(key, {}, digest, True) for key, digest in cur.fetchall() if key not in present]
            work.extend(historical[:2])
    conn.commit()
    return [(key, fields, digest, source.detail(key) if check else None)
            for key, fields, digest, check in work]


def save_case_tracked(cur, code, key, fields, digest, detail):
    """保存或更新单条病例并返回 (状态, 变更事件字典或 None)。"""
    url = canonical(key)
    cur.execute("INSERT IGNORE INTO crawl_links(source_key) VALUES (%s)", (key,))
    cur.execute("SELECT source_key FROM crawl_links WHERE source_key=%s FOR UPDATE", (key,))
    cur.fetchone()
    # 查询当前病例表也兼容历史导入和回滚后重新分配的病例 ID。
    path = url.split('/bingcheng/')[1]
    aliases = [f'{scheme}://{host}/bingcheng/{path}' for scheme in ('http','https')
               for host in ('www.haodf.com','haodf.com')]
    cur.execute("""SELECT id,gender,age,time,content,docName,docHospital,department,detailUrl,
        type,height,weight,illDuration,allergy,published_at,year_known,source,is_mock,case_uid
        FROM cases WHERE is_mock=0 AND
        TRIM(TRAILING '/' FROM SUBSTRING_INDEX(SUBSTRING_INDEX(detailUrl,'?',1),'#',1))
        IN (%s,%s,%s,%s) FOR UPDATE""", aliases)
    rows = cur.fetchall()
    cur.execute("""INSERT INTO crawl_memberships(source_key,code,list_hash,last_detail,checked_at)
        VALUES (%s,%s,%s,IF(%s,NOW(),NULL),NOW()) ON DUPLICATE KEY UPDATE
        checked_at=NOW(),list_hash=VALUES(list_hash),last_detail=COALESCE(VALUES(last_detail),last_detail)""",
        (key, code, digest, bool(detail)))
    cur.execute("UPDATE crawl_links SET review_needed=%s WHERE source_key=%s",(len(rows)>1,key))
    if len(rows) > 1:
        return 'review_count', None
    if not rows and not fields:
        cur.execute("DELETE FROM crawl_memberships WHERE source_key=%s AND code=%s",(key,code))
        return 'unchanged', None
    old = dict(zip(FIELDS, rows[0][1:8])) if rows else {}
    values = {}
    for name in FIELDS:
        raw = fields.get(name)
        if name == 'content':
            raw = detail or old.get(name) or raw
        values[name] = raw[:2000 if name == 'content' else 255] if raw and raw not in ('未知','无描述') else old.get(name)
    if rows and values == old:
        return 'unchanged', None
    if not values['content']:
        return 'failed', None
    visit_date = None
    for fmt in ('%Y-%m-%d','%Y/%m/%d','%Y.%m.%d'):
        try:
            visit_date = datetime.strptime(values['time'] or '', fmt).date()
            break
        except ValueError:
            pass
    params = [values[name] for name in FIELDS]
    saved_url = rows[0][8] if rows else url
    params.extend((content_hash(saved_url,values['content']),visit_date))
    if rows:
        existing_row = rows[0]
        existing_uid = existing_row[18] or key
        before_record = {
            'type': existing_row[9],
            'gender': existing_row[1],
            'age': existing_row[2],
            'time': existing_row[3],
            'department': existing_row[7],
            'docHospital': existing_row[6],
            'height': existing_row[10],
            'weight': existing_row[11],
            'illDuration': existing_row[12],
            'allergy': existing_row[13],
            'published_at': existing_row[14],
            'year_known': existing_row[15],
            'source': existing_row[16],
            'is_mock': existing_row[17],
        }
        cur.execute("""UPDATE cases SET gender=%s,age=%s,time=%s,content=%s,docName=%s,
            docHospital=%s,department=%s,content_hash=%s,published_at=COALESCE(%s,published_at),
            year_known=IF(published_at IS NULL,year_known,1),
            case_uid=COALESCE(case_uid,%s),crawled_at=NOW() WHERE id=%s""",
            (*params, existing_uid, existing_row[0]))
        after_published = visit_date or existing_row[14]
        after_year_known = 1 if after_published is not None else int(existing_row[15] or 0)
        after_record = {
            **before_record,
            'gender': values['gender'],
            'age': values['age'],
            'time': values['time'],
            'department': values['department'],
            'docHospital': values['docHospital'],
            'published_at': after_published,
            'year_known': after_year_known,
        }
        return 'updated', {
            'case_uid': existing_uid,
            'change_type': 'update',
            'existed_before': True,
            'existed_after': True,
            'before': extract_stat_payload(before_record),
            'after': extract_stat_payload(after_record),
        }

    year_known = 1 if visit_date else 0
    cur.execute("""INSERT INTO cases(gender,age,time,content,docName,docHospital,department,
        content_hash,published_at,year_known,type,detailUrl,case_uid,source,is_mock,crawled_at)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'haodf',0,NOW())""",
        (*params, bool(visit_date), code, url, key))
    after_record = {
        'type': code,
        'gender': values['gender'],
        'age': values['age'],
        'time': values['time'],
        'department': values['department'],
        'docHospital': values['docHospital'],
        'height': None,
        'weight': None,
        'illDuration': None,
        'allergy': None,
        'published_at': visit_date,
        'year_known': year_known,
        'source': 'haodf',
        'is_mock': 0,
    }
    return 'inserted', {
        'case_uid': key,
        'change_type': 'insert',
        'existed_before': False,
        'existed_after': True,
        'before': None,
        'after': extract_stat_payload(after_record),
    }


def save_case(cur, code, key, fields, digest, detail):
    status, _event = save_case_tracked(cur, code, key, fields, digest, detail)
    return status
