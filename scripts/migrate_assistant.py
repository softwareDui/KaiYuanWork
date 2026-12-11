"""课程库准备完成后，使用课程账号执行迁移。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from medical_app.assistant.migrations import migrate

if __name__ == "__main__":
    migrate()
