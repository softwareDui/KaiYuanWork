"""病例身份、栏目关联与按页事务。调用方在同一事务提交批次进度。"""
from datetime import datetime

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


def save_case(cur, code, key, fields, digest, detail):
    url = canonical(key)
    cur.execute("INSERT IGNORE INTO crawl_links(source_key) VALUES (%s)", (key,))
    cur.execute("SELECT source_key FROM crawl_links WHERE source_key=%s FOR UPDATE", (key,))
    cur.fetchone()
    # 查询当前病例表也兼容历史导入和回滚后重新分配的病例 ID。
    path = url.split('/bingcheng/')[1]
    aliases = [f'{scheme}://{host}/bingcheng/{path}' for scheme in ('http','https')
               for host in ('www.haodf.com','haodf.com')]
    cur.execute("""SELECT id,gender,age,time,content,docName,docHospital,department,detailUrl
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
        return 'review_count'
    if not rows and not fields:
        cur.execute("DELETE FROM crawl_memberships WHERE source_key=%s AND code=%s",(key,code))
        return 'unchanged'
    old = dict(zip(FIELDS, rows[0][1:8])) if rows else {}
    values = {}
    for name in FIELDS:
        raw = fields.get(name)
        if name == 'content':
            raw = detail or old.get(name) or raw
        values[name] = raw[:2000 if name == 'content' else 255] if raw and raw not in ('未知','无描述') else old.get(name)
    if rows and values == old:
        return 'unchanged'
    if not values['content']:
        return 'failed'
    visit_date = None
    for fmt in ('%Y-%m-%d','%Y/%m/%d','%Y.%m.%d'):
        try:
            visit_date = datetime.strptime(values['time'] or '', fmt).date()
            break
        except ValueError:
            pass
    params = [values[name] for name in FIELDS]
    saved_url = rows[0][-1] if rows else url
    params.extend((content_hash(saved_url,values['content']),visit_date))
    if rows:
        cur.execute("""UPDATE cases SET gender=%s,age=%s,time=%s,content=%s,docName=%s,
            docHospital=%s,department=%s,content_hash=%s,published_at=COALESCE(%s,published_at),
            year_known=IF(published_at IS NULL,year_known,1),crawled_at=NOW() WHERE id=%s""",
            (*params, rows[0][0]))
        return 'updated'
    cur.execute("""INSERT INTO cases(gender,age,time,content,docName,docHospital,department,
        content_hash,published_at,year_known,type,detailUrl,source,is_mock,crawled_at)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'haodf',0,NOW())""",
        (*params, bool(visit_date), code, url))
    return 'inserted'
