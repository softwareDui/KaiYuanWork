"""病例转换工具；结构升级统一委托 Flyway。"""
import hashlib
import os
import sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def content_hash(detail_url, content):
    raw = f"{(detail_url or '').strip()}|{(content or '').strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def parse_time_value(value):
    """返回 (published_at 或 None, year_known)。"""
    if not value:
        return None, 0
    s = str(value).strip()
    # 完整日期：YYYY-MM-DD 或 YYYY/MM/DD
    for sep in ("-", "/"):
        parts = s.split(sep)
        if len(parts) == 3 and len(parts[0]) == 4:
            try:
                y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
                return f"{y:04d}-{m:02d}-{d:02d}", 1
            except ValueError:
                continue
    return None, 0

def main():
    from medical_app.migrations import run_migrations
    run_migrations()

if __name__ == '__main__': main()
