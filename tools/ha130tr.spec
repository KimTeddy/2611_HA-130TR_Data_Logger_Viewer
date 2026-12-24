# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec: 로거 / 뷰어 / 주기 측정 exe 3개를 한 폴더(dist\HA130TR)로 빌드
#   .venv-build\Scripts\python -m PyInstaller --noconfirm --clean tools\ha130tr.spec
import os
import shutil

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
ICON = os.path.join(ROOT, "assets", "ha130tr.ico")      # tools/make_icon.py 로 생성
NAME = "HA130TR"
SAMPLE_CSV = "HA130TR_20261116_181509.csv"               # 장비 없이 뷰어를 써 보는 예제

EXCLUDES = ["PyQt5", "PyQt6", "PySide2", "PySide6", "scipy", "pandas", "IPython",
            "jupyter", "notebook", "pytest", "setuptools", "pkg_resources"]
HOOKS = {"matplotlib": {"backends": "TkAgg"}}           # Tk 창에만 그리므로 다른 백엔드는 넣지 않음


def analysis(script, hidden=()):
    return Analysis([os.path.join(ROOT, script)], pathex=[ROOT], hiddenimports=list(hidden),
                    excludes=EXCLUDES, hooksconfig=HOOKS)


logger_a = analysis("ha130tr_logger.py", ["serial.tools.list_ports"])
viewer_a = analysis("data_viewer.py")
rate_a = analysis("check_rate.py", ["serial.tools.list_ports"])

# Universal CRT(ucrtbase.dll, api-ms-win-*.dll)는 Windows 10/11 에 들어 있고 항상 시스템 것을 쓰므로 뺀다
DROP_BINARIES = ("ucrtbase.dll", "api-ms-win-")
for a in (logger_a, viewer_a, rate_a):
    a.binaries = [b for b in a.binaries if not os.path.basename(b[0]).lower().startswith(DROP_BINARIES)]


def exe(a, name, console):
    return EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name=name,
               console=console, upx=False, icon=ICON)


coll = COLLECT(
    exe(logger_a, "HA130TR-Logger", True), logger_a.binaries, logger_a.datas,
    exe(viewer_a, "HA130TR-Viewer", False), viewer_a.binaries, viewer_a.datas,
    exe(rate_a, "HA130TR-CheckRate", True), rate_a.binaries, rate_a.datas,
    upx=False, name=NAME,
)

# 라이선스 고지(이 프로그램 MIT + 함께 넣은 제3자 라이브러리)와 예제 CSV 를 exe 옆에 둔다
_out = os.path.join(DISTPATH, NAME)
shutil.copy2(os.path.join(ROOT, "LICENSE"), os.path.join(_out, "LICENSE.txt"))
shutil.copytree(os.path.join(ROOT, "licenses"), os.path.join(_out, "licenses"), dirs_exist_ok=True)
os.makedirs(os.path.join(_out, "data"), exist_ok=True)
shutil.copy2(os.path.join(ROOT, "data", SAMPLE_CSV), os.path.join(_out, "data", SAMPLE_CSV))
