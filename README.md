[![한국어](https://img.shields.io/badge/%ED%95%9C%EA%B5%AD%EC%96%B4-1f6feb?style=for-the-badge)](#ha-130tr-데이터-로거--뷰어) [![English](https://img.shields.io/badge/English-1f6feb?style=for-the-badge)](#ha-130tr-data-logger--viewer)

# HA-130TR 데이터 로거 & 뷰어

해암이엔지 **HA-130TR** 토크/RPM 인디케이터의 RS232C 출력을 실시간 그래프로 보여 주고 CSV로 기록하는 Windows용 도구입니다. 기록한 파일에서 구간을 골라 분석할 수도 있습니다.

## 구성

| 프로그램 (배포판 exe / 파이썬 파일) | 역할 |
|---|---|
| `HA130TR-Logger.exe` / `ha130tr_logger.py` | 창에서 포트를 골라 연결 · 실시간 토크/RPM 그래프 · **[기록 시작]\~[기록 종료]** 구간을 CSV로 저장 |
| `HA130TR-Viewer.exe` / `data_viewer.py` | CSV 목록에서 파일 선택 · **드래그로 구간 선택 → 바로 통계** |
| `HA130TR-LoggerCLI.exe` / `ha130tr_logger.py --no-plot` | 창 없이 시작하자마자 기록 (Ctrl+C로 저장 후 종료) |
| `HA130TR-CheckRate.exe` / `check_rate.py` | 장비 송신 주기와 통신 설정 점검 |

## 주요 기능

- **로거**
  - 창 위쪽에서 포트·통신 속도·토크 단위를 고르고 연결합니다. LED와 상태 글로 수신 상태(Hz)가 보입니다.
  - 켜 둔 채 여러 번 기록할 수 있고 기록마다 새 파일이 생깁니다. 파일 이름에 접미사를 붙일 수 있습니다. 단축키 F5 = 기록 시작, F6 = 기록 종료.
  - 행마다 바로 저장하므로 프로그램이 비정상 종료돼도 그때까지의 데이터는 남습니다.
  - 연결이 끊기면 1초마다 다시 연결하고 같은 파일에 이어서 기록합니다.
  - 연결, 기록, 수신 없음 같은 일은 이벤트 로그에 시각과 함께 남습니다.
- **뷰어**: 구간의 평균, 표준편차, 최소·최대, 피크-피크, RMS, 변화량, 샘플링 주기를 계산합니다. 선택 구간 확대, 결과 복사(Excel에 바로 붙여넣기), 선택 구간 CSV 저장을 지원합니다.
- **화면 언어**: 한국어 / English. 바꿔도 연결과 기록이 끊기지 않습니다.
- **가상 장비**: 포트 목록 맨 끝의 `SIM` 을 고르면 장비 없이 연습·시험할 수 있습니다. 연결하면 상태 글에 "가상 장비" 가 붙어 실제 장비와 헷갈리지 않습니다.

## 빠른 시작

### 방법 A: 릴리스에서 받기 (Python 불필요)

1. [Releases](https://github.com/KimTeddy/2611_HA-130TR_Data_Logger_Viewer/releases) 에서 `HA130TR-v<버전>-win64.zip` 을 받아 압축을 풉니다 (Windows 10/11 64비트).
2. `HA130TR` 폴더의 `HA130TR-Logger.exe` 를 더블클릭합니다.
3. 포트를 고르고 **[연결]** → **[● 기록 시작]** (F5) 을 누릅니다. 끝낼 때는 **[■ 기록 종료]** (F6). 기록한 파일은 **[뷰어로 열기]** 로 바로 볼 수 있습니다.

#### 처음 실행할 때 경고

"Windows의 PC 보호" 창이 뜨면 **추가 정보 → 실행** 을 누릅니다. 코드 서명이 없는 exe 라서 나오는 경고이고, 프로그램 코드로는 없앨 수 없습니다.

- 압축을 풀기 **전에** zip 파일을 오른쪽 클릭 → **속성** → 아래쪽 **차단 해제** 를 체크하고 확인을 누르면, 푼 exe 에서는 이 경고가 뜨지 않습니다.

#### 알아 두면 좋은 것

- **장비 없이 연습**: 포트 목록 맨 끝의 `SIM` (가상 장비)을 고르고 [연결] 합니다. `HA130TR-Logger.exe --sim` 은 시작하면서 바로 연결합니다. `HA130TR-LoggerCLI.exe` 와 `HA130TR-CheckRate.exe` 도 `--sim` 을 받습니다.
- **옵션**: 명령 프롬프트에서 실행하거나(예: `HA130TR-Logger.exe --port COM5 --unit N`) 바로 가기의 대상 끝에 붙입니다. `--port` 를 주면 시작하면서 그 포트에 연결합니다. 전체 옵션은 [로거 문서](docs/ha130tr_logger.md#3-실행) 에 있습니다.
- **콘솔 기록 모드**: `HA130TR-LoggerCLI.exe` 는 창 없이 바로 기록합니다. 기본 포트는 `COM4` 이고, 열 수 없으면 다른 포트를 물어봅니다 (`COM5` 또는 `5` 입력).
- **저장 위치**: CSV 는 exe 옆의 `data\` 에 저장되고(로거에서 바꿀 수 있음), 뷰어도 이 폴더를 엽니다. 예제 데이터가 미리 들어 있습니다.
- **설정과 로그**: 창 크기, 마지막 포트, 언어 같은 설정은 사용자별로 저장됩니다. 동작 기록은 exe 옆의 `logs\` 에 남습니다.

### 방법 B: Python 으로 실행

Python 3.10 이상(python.org) 또는 [uv](https://docs.astral.sh/uv/) 가 필요합니다.
`run_logger.bat` / `run_viewer.bat` 을 처음 실행하면 프로젝트 폴더에 `.venv` 를 만들고 `requirements.txt` (pyserial, numpy, PySide6-Essentials, pyqtgraph)를 설치합니다. 인터넷은 이때 한 번만 필요합니다.

| 실행 | 명령 |
|---|---|
| 로거 | `run_logger.bat` 더블클릭 또는 `python ha130tr_logger.py` |
| 로거 (가상 장비로 바로 연결) | `run_logger.bat --sim` |
| 콘솔 기록 모드 | `run_logger.bat --no-plot --port COM4 --suffix A` (가상 장비는 `--sim`) |
| 뷰어 | `run_viewer.bat` 더블클릭 또는 `python data_viewer.py` |
| 포트 목록 | `python ha130tr_logger.py --list` |
| 주기 측정 | `python check_rate.py --port COM4 --duration 10` |

> 예제 데이터 [`data/HA130TR_20261116_181509.csv`](data/HA130TR_20261116_181509.csv) 가 들어 있어서, 장비 없이도 뷰어를 바로 써 볼 수 있습니다.

## 화면 설명

### 로거

![로거 화면: 번호별 영역](docs/images/ko/logger.png)

| 번호 | 영역 | 설명 |
|---|---|---|
| ① | 포트 | USB-시리얼 변환기의 COM 포트. ↻ 로 목록을 새로 읽습니다. 목록 맨 끝의 **`SIM`** 은 가상 장비입니다 (장비 없이 연습·시험) |
| ② | 통신 속도 · 토크 단위 | 통신 속도는 장비 F-10 설정과 같게(기본 9600 bps). 단위는 장비 F-13 설정과 같게 고릅니다(기본 N.m). 장비는 단위를 보내지 않으므로 CSV 열 이름과 그래프에만 쓰입니다 |
| ③ | 연결 / 연결 해제 | 기록 중에 연결을 끊으려 하면 기록을 저장하고 끊을지 묻습니다 |
| ④ | 연결 상태 | 초록 = 수신 중(수신 주파수, 가상 장비면 "가상 장비" 표시), 노랑 = 데이터 기다리는 중 또는 2초 넘게 수신 없음, 빨강 = 연결 끊김(1초마다 다시 연결), 회색 = 연결 안 됨 |
| ⑤ | 화면 언어 | 한국어 / English. 로거와 뷰어가 같은 설정을 씁니다 |
| ⑥ | 현재 값 | 토크, 회전수, 수신 주기(최근 평균), 받은 사이클 수 |
| ⑦ | CSV 기록 | 파일 이름 접미사(입력 칸에서 Enter = 기록 시작), 저장될 파일 이름, 저장 폴더 [변경…] [폴더 열기], **[● 기록 시작] / [■ 기록 종료]** 버튼(기록 중에는 경과 시간), 기록한 행 수. 단축키 **F5 = 기록 시작, F6 = 기록 종료** (창 안 어디서나, 같은 키를 두 번 눌러도 반대로 바뀌지 않음) |
| ⑧ | 마지막 기록 | 방금 저장한 파일의 행 수, 길이, 수신 주기. **[뷰어로 열기]** 로 그 파일을 뷰어에서 엽니다 |
| ⑨ | 그래프 도구 | 표시 구간(5\~600 s), 일시정지, ▶ 실시간(최신 데이터 따라가기), 지우기(그래프만 지움, CSV는 그대로) |
| ⑩ | 그래프 | 토크 / 회전수 2단, 시간축 공유. **빨간 배경 = 기록한 구간**. 마우스 휠 = 시간축 확대/축소, 끌기 = 시간축 이동. 세로축은 보이는 데이터에 자동으로 맞춰집니다 |
| ⑪ | 이벤트 로그 | 연결, 기록 시작/종료, 수신 없음, 재연결 등. 경고는 주황, 오류는 빨강 |
| ⑫ | 상태 줄 | 연결한 포트와 통신 설정, 저장 폴더 |

### 뷰어

![뷰어 화면: 번호별 영역](docs/images/ko/viewer.png)

| 번호 | 영역 | 설명 |
|---|---|---|
| ① | 로그 파일 | 폴더의 CSV 목록(최신순). 클릭하면 엽니다. [새로고침] [폴더 변경…] [폴더 열기]. 로거가 새 파일을 만들면 목록이 저절로 바뀝니다 |
| ② | 파일 | [열기…] 와 지금 연 파일의 행 수, 길이, 수신 끊김 횟수. CSV 파일을 창에 끌어다 놓아도 열립니다 |
| ③ | 화면 언어 | 한국어 / English |
| ④ | 그래프 | 열마다 하나씩, 시간축 공유. **왼쪽 버튼 끌기 = 구간 선택**(파란 영역), 영역의 가장자리나 가운데를 끌어 조정, 마우스 휠 = 시간축 확대/축소, 오른쪽 버튼 끌기 = 시간축 이동. 2초 넘게 끊긴 곳은 선이 끊겨 보입니다 |
| ⑤ | 커서 값 | 마우스 위치의 경과 시간, 시각, 값 |
| ⑥ | 일반 항목 | 시작/종료 시각, 구간 길이와 위치, 샘플 수, 평균 주기, 샘플링 주파수, 수신 끊김 횟수 |
| ⑦ | 통계 | 평균, 표준편차, 최소/최대와 그 위치, 피크-피크, RMS, 시작값, 끝값, 변화량, 유효 샘플 수 |
| ⑧ | 보기 | 선택 구간 확대, 전체 보기, 이전 보기, 선택 해제, 이전 선택 |
| ⑨ | 결과 | 분석 결과 복사(Excel에 붙여넣으면 표가 됨), 선택 구간을 CSV로 저장(뷰어로 다시 열 수 있음) |

구간을 고르지 않았을 때는 파일 전체를 분석합니다.

## 장비 설정

RS232C **9600 bps, 8N1**, F-09 ID = `00` (Stream mode). 단위는 장비가 보내지 않으므로 F-13 설정에 맞춰 로거의 토크 단위(또는 `--unit`)를 고릅니다 (기본 `N.m`).

## CSV 형식

```csv
Timestamp,Interval_ms,Torque_N.m,RPM
2026-11-16 18:15:10.459,,-2.5,5.0
2026-11-16 18:15:10.523,64,-2.5,5.0
```

- 파일 이름은 `HA130TR_<기록 시작 시각>[_접미사].csv` 입니다.
- `Torque_` 뒤는 로거에서 고른 토크 단위입니다 (기본 `N.m`, 예제 파일은 `kgf`).
- UTF-8 BOM이라 Excel에서 한글이 깨지지 않습니다.
- 수신 주기는 약 66 ms(≈15 Hz)이고, `Interval_ms` 가 2000을 넘는 행은 수신이 끊겼던 곳입니다.

## 문서

[로거](docs/ha130tr_logger.md) · [뷰어](docs/data_viewer.md) · [주기 측정](docs/check_rate.md)

## exe 빌드

`tools\build_exe.bat` 을 실행합니다.

- python.org 의 Python 3.10 이상(`py` 런처)이 필요합니다.
- 전용 가상환경 `.venv-build` 를 만든 뒤 PyInstaller 로 `dist\HA130TR\` 폴더(약 120 MB, exe 4개)를 만듭니다.
- 이 폴더를 통째로 복사해 씁니다.

README 화면 캡처는 `tools\make_screenshots.py` 로 다시 만들 수 있습니다.

## 라이선스

- 소스 코드는 [MIT 라이선스](LICENSE) 입니다 (Copyright (c) 2026 KimTeddy).
- Windows 배포판에는 각자의 라이선스를 따르는 제3자 소프트웨어가 함께 들어 있습니다: Python 런타임, Qt 6 / Qt for Python (PySide6, LGPL-3.0), pyqtgraph, NumPy, pySerial, colorama.
  자세한 내용은 [licenses/THIRD_PARTY_NOTICES.md](licenses/THIRD_PARTY_NOTICES.md) 를 보세요. 같은 파일이 배포 zip 에도 들어 있습니다.
- 비공식 도구입니다. HA-130TR 제조사가 만들거나 보증한 것이 아니며, 제조사 문서는 들어 있지 않습니다.

---

[![한국어](https://img.shields.io/badge/%ED%95%9C%EA%B5%AD%EC%96%B4-1f6feb?style=for-the-badge)](#ha-130tr-데이터-로거--뷰어) [![English](https://img.shields.io/badge/English-1f6feb?style=for-the-badge)](#ha-130tr-data-logger--viewer)

# HA-130TR Data Logger & Viewer

A Windows toolkit for the HAIAM **HA-130TR** torque/RPM indicator. It plots the RS232C output live and records it to CSV. You can then select any range of a recording and analyze it.

## Contents

| Program (release exe / Python file) | Purpose |
|---|---|
| `HA130TR-Logger.exe` / `ha130tr_logger.py` | Choose a port and connect in the window · live torque/RPM plot · saves the **[Start]–[Stop] recording** range to CSV |
| `HA130TR-Viewer.exe` / `data_viewer.py` | Pick a file from the CSV list · **drag to select a range → instant statistics** |
| `HA130TR-LoggerCLI.exe` / `ha130tr_logger.py --no-plot` | Records as soon as it starts, without a window (Ctrl+C saves and quits) |
| `HA130TR-CheckRate.exe` / `check_rate.py` | Check the device's transmit rate and serial settings |

## Features

- **Logger**
  - Choose the port, baud rate and torque unit at the top of the window and connect. An LED and a status text show the link state (receive rate in Hz).
  - Record as many times as you like without restarting, each recording to a new file. You can add a suffix to the file name. Shortcuts: F5 = start recording, F6 = stop recording.
  - Every row is written to disk at once, so the data up to that point survives a crash.
  - If the link drops, it reconnects every second and keeps recording to the same file.
  - Events such as connecting, recording and missing data go to the event log with a timestamp.
- **Viewer**: computes mean, std dev, min/max, peak-to-peak, RMS, change and sampling rate for the selected range. Supports zoom to selection, copy results (pastes straight into Excel) and saving the selection as CSV.
- **Display language**: 한국어 / English. Switching keeps the connection and the recording going.
- **Virtual device**: choose `SIM` at the end of the port list to practice and test without the device. Once connected, the status text says "Virtual device" so it can't be mistaken for the real one.

## Quick start

### Option A: download a release (no Python needed)

1. Download `HA130TR-v<version>-win64.zip` from [Releases](https://github.com/KimTeddy/2611_HA-130TR_Data_Logger_Viewer/releases) and unzip it (Windows 10/11, 64-bit).
2. Double-click `HA130TR-Logger.exe` in the `HA130TR` folder.
3. Choose a port, click **[Connect]**, then **[● Start recording]** (F5). To finish, click **[■ Stop recording]** (F6). Click **[Open in viewer]** to look at the file you just recorded.

#### Warning on first run

If a "Windows protected your PC" dialog appears, click **More info → Run anyway**. Windows shows it because the exe is not code-signed; the program itself cannot turn it off.

- **Before** unzipping, right-click the zip file → **Properties** → check **Unblock** at the bottom and click OK. The unzipped exe files then run without this warning.

#### Good to know

- **Practice without the device**: choose `SIM` (virtual device) at the end of the port list and click [Connect]. `HA130TR-Logger.exe --sim` connects to it at startup. `HA130TR-LoggerCLI.exe` and `HA130TR-CheckRate.exe` also take `--sim`.
- **Options**: run the exe from a command prompt (for example `HA130TR-Logger.exe --port COM5 --unit N`) or add them to the end of a shortcut's target. With `--port`, the logger connects to that port at startup. All options are listed in the [logger doc](docs/ha130tr_logger.md#3-실행) (Korean).
- **Console recording**: `HA130TR-LoggerCLI.exe` records right away without a window. It uses `COM4` by default; if that can't be opened, it asks for another port (type `COM5` or just `5`).
- **Where files go**: CSV files are saved in `data\` next to the exe (you can change it in the logger), and the viewer opens that folder. The sample data is already there.
- **Settings and logs**: settings such as the window size, the last port and the language are saved per user. A run log is written to `logs\` next to the exe.

### Option B: run with Python

You need Python 3.10+ (python.org) or [uv](https://docs.astral.sh/uv/).
The first time you run `run_logger.bat` or `run_viewer.bat`, it creates `.venv` in the project folder and installs `requirements.txt` (pyserial, numpy, PySide6-Essentials, pyqtgraph). An internet connection is needed only that once.

| Run | Command |
|---|---|
| Logger | double-click `run_logger.bat`, or `python ha130tr_logger.py` |
| Logger (connect to the virtual device at once) | `run_logger.bat --sim` |
| Console recording | `run_logger.bat --no-plot --port COM4 --suffix A` (`--sim` for the virtual device) |
| Viewer | double-click `run_viewer.bat`, or `python data_viewer.py` |
| List ports | `python ha130tr_logger.py --list` |
| Rate check | `python check_rate.py --port COM4 --duration 10` |

> Sample data [`data/HA130TR_20261116_181509.csv`](data/HA130TR_20261116_181509.csv) is included, so you can try the viewer without the device.

## Screen layout

### Logger

![Logger window: numbered areas](docs/images/en/logger.png)

| No. | Area | Description |
|---|---|---|
| ① | Port | COM port of the USB-serial adapter. ↻ reads the list again. **`SIM`** at the end of the list is a virtual device (practice and testing without the device) |
| ② | Baud rate · Torque unit | Set the baud rate to match the device's F-10 setting (default 9600 bps). Choose the unit that matches its F-13 setting (default N.m). The device does not send units, so it is used only for the CSV column name and the plot |
| ③ | Connect / Disconnect | If you disconnect while recording, it asks whether to save the recording and disconnect |
| ④ | Link state | Green = receiving (receive rate; "Virtual device" when connected to SIM), yellow = waiting for data or nothing received for over 2 s, red = link lost (reconnects every second), gray = not connected |
| ⑤ | Display language | 한국어 / English. The logger and the viewer share this setting |
| ⑥ | Current values | Torque, speed, receive period (recent mean), cycles received |
| ⑦ | CSV recording | File name suffix (Enter in the box = start recording), the file name to be used, save folder [Change…] [Open folder], the **[● Start recording] / [■ Stop recording]** button (shows the elapsed time while recording), rows recorded. Shortcuts **F5 = start recording, F6 = stop recording** (anywhere in the window; pressing the same key twice never does the opposite) |
| ⑧ | Last recording | Rows, length and receive period of the file just saved. **[Open in viewer]** opens that file in the viewer |
| ⑨ | Plot tools | Time window (5–600 s), Pause, ▶ Live (follow the latest data), Clear (clears only the plot; the CSV stays) |
| ⑩ | Plots | Torque / speed in two rows sharing the time axis. **Red background = recorded range**. Mouse wheel = zoom the time axis, drag = pan it. The vertical axis fits the visible data automatically |
| ⑪ | Event log | Connecting, recording start/stop, missing data, reconnects and so on. Warnings in orange, errors in red |
| ⑫ | Status bar | Connected port and serial settings, save folder |

### Viewer

![Viewer window: numbered areas](docs/images/en/viewer.png)

| No. | Area | Description |
|---|---|---|
| ① | Log files | CSV files in the folder, newest first. Click one to open it. [Refresh] [Change folder…] [Open folder]. The list updates by itself when the logger creates a new file |
| ② | File | [Open…] and the open file's rows, length and reception gaps. You can also drop a CSV file onto the window |
| ③ | Display language | 한국어 / English |
| ④ | Plots | One per column, sharing the time axis. **Left-button drag = select a range** (blue area), drag its edges or middle to adjust it, mouse wheel = zoom the time axis, right-button drag = pan it. The line breaks where reception stopped for over 2 s |
| ⑤ | Cursor readout | Elapsed time, clock time and value at the mouse position |
| ⑥ | General | Start/end time, length and position of the range, samples, mean period, sampling rate, reception gaps |
| ⑦ | Statistics | Mean, std dev, min/max and where they occur, peak-to-peak, RMS, first value, last value, change, valid samples |
| ⑧ | View | Zoom to selection, Show all, Previous view, Clear selection, Previous selection |
| ⑨ | Results | Copy results (pastes into Excel as a table), save the selection as CSV (the viewer can open it again) |

With no range selected, the whole file is analyzed.

## Device settings

RS232C **9600 bps, 8N1**, F-09 ID = `00` (Stream mode). The device does not send units, so choose the logger's torque unit (or `--unit`) to match its F-13 setting (default `N.m`).

## CSV format

```csv
Timestamp,Interval_ms,Torque_N.m,RPM
2026-11-16 18:15:10.459,,-2.5,5.0
2026-11-16 18:15:10.523,64,-2.5,5.0
```

- Files are named `HA130TR_<recording start time>[_suffix].csv`.
- The part after `Torque_` is the torque unit chosen in the logger (default `N.m`; the sample file uses `kgf`).
- Saved as UTF-8 with BOM so Excel opens it cleanly.
- Samples arrive about every 66 ms (≈15 Hz). A row whose `Interval_ms` is over 2000 marks a reception gap.

## Docs (Korean)

[Logger](docs/ha130tr_logger.md) · [Viewer](docs/data_viewer.md) · [Rate check](docs/check_rate.md)

## Building the exe

Run `tools\build_exe.bat`.

- It needs Python 3.10+ from python.org (the `py` launcher).
- It creates its own `.venv-build` and builds `dist\HA130TR\` (about 120 MB, 4 exe files) with PyInstaller.
- Copy that whole folder to use it.

The README screenshots can be regenerated with `tools\make_screenshots.py`.

## License

- The source code is released under the [MIT License](LICENSE) (Copyright (c) 2026 KimTeddy).
- The Windows release also contains third-party software under its own licenses: the Python runtime, Qt 6 / Qt for Python (PySide6, LGPL-3.0), pyqtgraph, NumPy, pySerial and colorama.
  See [licenses/THIRD_PARTY_NOTICES.md](licenses/THIRD_PARTY_NOTICES.md); the same files are included in the release zip.
- This is an unofficial tool. It is not made or endorsed by the manufacturer of the HA-130TR, and no manufacturer documents are included.
