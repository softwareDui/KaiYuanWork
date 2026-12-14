"""所有路径相对项目根目录定位，业务模块不依赖自身的目录深度。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
