r"""
HA-130TR 데이터 뷰어 / 구간 분석

    python data_viewer.py               # 마지막으로 본 폴더 (처음에는 ./data)
    python data_viewer.py D:\logs       # 다른 폴더
    python data_viewer.py 파일.csv       # 파일을 열어서 시작

창: ha130tr/gui/viewer_window.py, CSV 읽기/분석: ha130tr/logdata.py
"""
import sys

from ha130tr.gui.viewer_window import main

if __name__ == "__main__":
    sys.exit(main())
