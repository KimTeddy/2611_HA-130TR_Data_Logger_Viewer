# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec: exe 4개를 한 폴더(dist\HA130TR)로 빌드
#   HA130TR-Logger.exe     로거 (창)
#   HA130TR-Viewer.exe     데이터 뷰어 (창)
#   HA130TR-LoggerCLI.exe  콘솔 기록 모드 (창 없이 바로 기록)
#   HA130TR-CheckRate.exe  수신 주기 측정 (콘솔)
#   .venv-build\Scripts\python -m PyInstaller --noconfirm --clean tools\ha130tr.spec
import os
import shutil

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
ICON = os.path.join(ROOT, "assets", "ha130tr.ico")  # tools/make_icon.py 로 생성
NAME = "HA130TR"
SAMPLE_CSV = "HA130TR_20261116_181509.csv"  # 장비 없이 뷰어를 써 보는 예제

EXCLUDES = [
    "tkinter", "matplotlib", "PIL", "scipy", "pandas", "IPython", "PyQt5", "PyQt6", "PySide2",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel", "PySide6.QtWebSockets", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.Qt3DCore",
    "PySide6.QtMultimedia", "PySide6.QtBluetooth", "PySide6.QtNetwork", "PySide6.QtSql",
    # 주의: pyqtgraph 0.14 는 import 할 때 QtOpenGL/QtOpenGLWidgets/QtSvg 를 쓰므로 빼면 안 됨
    "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtDesigner", "PySide6.QtHelp",
    "pyqtgraph.opengl", "pyqtgraph.examples", "pyqtgraph.jupyter",
    "pytest", "setuptools", "pkg_resources",
]
CLI_EXCLUDES = EXCLUDES + ["PySide6", "shiboken6", "pyqtgraph", "numpy"]
# 함께 끌려 들어오지만 쓰지 않는 것은 뺀다.
#  - 가상 키보드 입력기(qtvirtualkeyboardplugin → Qt6VirtualKeyboard): Qt 에서 GPL 전용이라 배포에 넣지 않음.
#    이것만 쓰는 Qt6Quick / Qt6Qml* 도 함께 뺌
#  - PDF 그림 플러그인(qpdf → Qt6Pdf): 위 EXCLUDES 의 QtPdf 와 같은 뜻
#  - Universal CRT(ucrtbase.dll, api-ms-win-*.dll): Windows 10/11 에 들어 있고 항상 시스템 것을 씀
#  - 소프트웨어 OpenGL(opengl32sw.dll, 약 20 MB): 그래프를 OpenGL 없이 그리므로 쓰지 않음
#  - Qt 번역 파일(PySide6\translations): 화면 글자는 ha130tr.i18n 으로 바꾸므로 쓰지 않음
#  - pyqtgraph 색상표 데이터(pyqtgraph\colors\maps, CC BY/CC0 등 따로 된 라이선스): 색상표를 쓰지 않음
DROP_BINARIES = (
    "qtvirtualkeyboardplugin", "qt6virtualkeyboard", "qt6quick", "qt6qml", "qpdf", "qt6pdf",
    "ucrtbase.dll", "api-ms-win-", "opengl32sw.dll",
)
DROP_DATA_DIRS = tuple(os.path.join(*d) + os.sep for d in (("PySide6", "translations"), ("pyqtgraph", "colors", "maps")))


def analysis(script, hidden=(), excludes=EXCLUDES):
    a = Analysis([os.path.join(ROOT, script)], pathex=[ROOT], hiddenimports=list(hidden), excludes=excludes)
    a.binaries = [b for b in a.binaries if not os.path.basename(b[0]).lower().startswith(DROP_BINARIES)]
    a.datas = [d for d in a.datas if not os.path.normpath(d[0]).startswith(DROP_DATA_DIRS)]
    return a


logger_a = analysis("ha130tr_logger.py", ["serial.tools.list_ports", "ha130tr.cli", "ha130tr.sim"])
viewer_a = analysis("data_viewer.py")
cli_a = analysis(os.path.join("tools", "entry_logger_cli.py"), ["serial.tools.list_ports", "ha130tr.sim"], CLI_EXCLUDES)
rate_a = analysis("check_rate.py", ["serial.tools.list_ports"], CLI_EXCLUDES)


def exe(a, name, console):
    return EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name=name, console=console, upx=False, icon=ICON)


coll = COLLECT(
    exe(logger_a, "HA130TR-Logger", False), logger_a.binaries, logger_a.datas,
    exe(viewer_a, "HA130TR-Viewer", False), viewer_a.binaries, viewer_a.datas,
    exe(cli_a, "HA130TR-LoggerCLI", True), cli_a.binaries, cli_a.datas,
    exe(rate_a, "HA130TR-CheckRate", True), rate_a.binaries, rate_a.datas,
    upx=False, name=NAME,
)

# 라이선스 고지(이 프로그램 MIT + 함께 넣은 제3자 라이브러리)와 예제 CSV 를 exe 옆에 둔다
_out = os.path.join(DISTPATH, NAME)
shutil.copy2(os.path.join(ROOT, "LICENSE"), os.path.join(_out, "LICENSE.txt"))
shutil.copytree(os.path.join(ROOT, "licenses"), os.path.join(_out, "licenses"), dirs_exist_ok=True)
os.makedirs(os.path.join(_out, "data"), exist_ok=True)
shutil.copy2(os.path.join(ROOT, "data", SAMPLE_CSV), os.path.join(_out, "data", SAMPLE_CSV))
