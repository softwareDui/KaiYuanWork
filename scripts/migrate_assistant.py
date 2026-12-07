"""显式执行 Flyway；不会重新导入病例。"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from medical_app.migrations import run_migrations
if __name__ == '__main__': run_migrations()
