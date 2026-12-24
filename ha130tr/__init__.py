"""HA-130TR 데이터 로거 & 뷰어 공통 코드 (통신, CSV 기록, CSV 분석, 다국어).

화면(Qt) 코드는 ha130tr.gui 에 있고, 이 패키지의 나머지는 Qt 없이 동작한다 (콘솔 기록 모드에서도 씀).
"""

import sys
from pathlib import Path

__version__ = "0.2.0"

# 기본 저장 폴더의 기준: exe 로 실행하면 exe 가 있는 폴더, 아니면 저장소 폴더
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = APP_DIR / "data"
