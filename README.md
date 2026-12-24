[![한국어](https://img.shields.io/badge/%ED%95%9C%EA%B5%AD%EC%96%B4-1f6feb?style=for-the-badge)](#ha-130tr-데이터-로거--뷰어) [![English](https://img.shields.io/badge/English-1f6feb?style=for-the-badge)](#ha-130tr-data-logger--viewer)

# HA-130TR 데이터 로거 & 뷰어

해암이엔지 **HA-130TR** 토크/RPM 인디케이터의 RS232C 출력을 실시간으로 그래프에 띄우고 CSV로 기록한 뒤, 구간을 골라 분석하는 Windows용 도구입니다.

## 구성

| 프로그램 (배포판 exe / 파이썬 파일) | 역할 |
|---|---|
| `HA130TR-Logger.exe` / `ha130tr_logger.py` | 실시간 Torque/RPM 그래프 · **[기록 시작]\~[기록 종료]** 구간을 CSV로 저장 |
| `HA130TR-Viewer.exe` / `data_viewer.py` | CSV 목록에서 파일 선택 · **드래그로 구간 선택 → 즉시 통계** |
| `HA130TR-CheckRate.exe` / `check_rate.py` | 장비 송신 주기와 통신 설정 점검 |

## 주요 기능

- **로거**: 켜 둔 채 여러 번 기록할 수 있고 기록마다 새 파일이 생깁니다. 파일명 접미사를 지정할 수 있고, 행마다 바로 저장해 비정상 종료돼도 데이터가 남습니다. 연결이 끊기면 자동으로 다시 연결합니다.
- **뷰어**: 구간의 평균, 표준편차, 최소·최대, 피크-피크, RMS, 변화량, 샘플링 주기를 계산합니다. 선택 구간 확대, 결과 복사(Excel에 바로 붙여넣기), 선택 구간 CSV 저장을 지원합니다.

## 빠른 시작

### 방법 A: 릴리스에서 받기 (Python 불필요)

1. [Releases](https://github.com/KimTeddy/2611_HA-130TR_Data_Logger_Viewer/releases) 에서 `HA130TR-v<버전>-win64.zip` 을 받아 압축을 풉니다 (Windows 10/11 64비트).
2. `HA130TR` 폴더의 exe 를 더블클릭합니다.
3. "Windows의 PC 보호" 창이 뜨면 **추가 정보 → 실행** 을 누릅니다. 코드 서명이 없는 exe 라서 나오는 경고입니다.

- **포트**: 로거와 주기 측정은 기본으로 `COM4` 를 씁니다. 열 수 없으면 사용 가능한 포트를 보여 주고 다른 포트를 물어봅니다 (`COM5` 또는 `5` 입력).
- **옵션**: 옵션을 주려면 명령 프롬프트에서 실행하거나(예: `HA130TR-Logger.exe --port COM5 --unit N`) 바로 가기의 대상 끝에 붙입니다. exe 도 아래 파이썬판과 같은 옵션을 받습니다.
- **저장 위치**: CSV 는 exe 옆의 `data\` 에 저장되고, 뷰어도 이 폴더를 엽니다. 예제 데이터가 미리 들어 있습니다.

### 방법 B: Python 으로 실행

```bash
pip install -r requirements.txt     # pyserial, matplotlib (Anaconda base에서 바로 동작)
```

| 실행 | 명령 |
|---|---|
| 로거 | `run_logger.bat` 더블클릭 또는 `python ha130tr_logger.py --port COM4` |
| 뷰어 | `run_viewer.bat` 더블클릭 또는 `python data_viewer.py` |
| 포트 목록 | `python ha130tr_logger.py --list` |

> 예제 데이터 [`data/HA130TR_20261116_181509.csv`](data/HA130TR_20261116_181509.csv)가 들어 있어서, 장비 없이도 뷰어를 바로 써 볼 수 있습니다.

## 장비 설정

RS232C **9600 bps, 8N1**, F-09 ID = `00` (Stream mode). 단위는 장비가 보내지 않으므로 F-13 설정에 맞춰 `--unit`을 지정합니다 (기본 `kgf`).

## CSV 형식

```csv
Timestamp,Interval_ms,Torque_kgf,RPM
2026-11-16 18:15:10.459,,-2.5,5.0
2026-11-16 18:15:10.523,64,-2.5,5.0
```

UTF-8 BOM이라 Excel에서 한글이 깨지지 않습니다. 수신 주기는 약 66 ms(≈15 Hz)입니다.

## 문서

[로거](docs/ha130tr_logger.md) · [뷰어](docs/data_viewer.md) · [주기 측정](docs/check_rate.md)

## exe 빌드

`tools\build_exe.bat` 을 실행합니다. python.org 의 Python 3.10 이상(`py` 런처)이 필요하고, 전용 가상환경 `.venv-build` 를 만든 뒤 PyInstaller 로 `dist\HA130TR\` 폴더(약 100 MB)를 만듭니다. 이 폴더를 통째로 복사해 씁니다.

## 라이선스

- 소스 코드는 [MIT 라이선스](LICENSE) 입니다 (Copyright (c) 2026 KimTeddy).
- Windows 배포판에는 각자의 라이선스를 따르는 제3자 소프트웨어가 함께 들어 있습니다: Python 런타임(Tcl/Tk 포함), Matplotlib, NumPy, Pillow, pySerial 과 그 의존 패키지.
  자세한 내용은 [licenses/THIRD_PARTY_NOTICES.md](licenses/THIRD_PARTY_NOTICES.md) 를 보세요. 같은 파일이 배포 zip 에도 들어 있습니다.
- 비공식 도구입니다. HA-130TR 제조사가 만들거나 보증한 것이 아니며, 제조사 문서는 들어 있지 않습니다.

---

[![한국어](https://img.shields.io/badge/%ED%95%9C%EA%B5%AD%EC%96%B4-1f6feb?style=for-the-badge)](#ha-130tr-데이터-로거--뷰어) [![English](https://img.shields.io/badge/English-1f6feb?style=for-the-badge)](#ha-130tr-data-logger--viewer)

# HA-130TR Data Logger & Viewer

A Windows toolkit for the HAIAM **HA-130TR** torque/RPM indicator: plot its RS232C output live, record it to CSV, and analyze any selected range.

## Contents

| Program (release exe / Python file) | Purpose |
|---|---|
| `HA130TR-Logger.exe` / `ha130tr_logger.py` | Live Torque/RPM plot · saves the **[Start]–[Stop] recording** range to CSV |
| `HA130TR-Viewer.exe` / `data_viewer.py` | Pick a file from the CSV list · **drag to select a range → instant statistics** |
| `HA130TR-CheckRate.exe` / `check_rate.py` | Check the device's transmit rate and serial settings |

## Features

- **Logger**: record as many times as you like without restarting, each recording to a new file. Supports a filename suffix and flushes every row, so data survives a crash. Reconnects automatically if the link drops.
- **Viewer**: computes mean, std dev, min/max, peak-to-peak, RMS, change and sampling rate for the selected range. Supports zoom to selection, copy results (pastes straight into Excel) and saving the selection as CSV.

## Quick start

### Option A: download a release (no Python needed)

1. Download `HA130TR-v<version>-win64.zip` from [Releases](https://github.com/KimTeddy/2611_HA-130TR_Data_Logger_Viewer/releases) and unzip it (Windows 10/11, 64-bit).
2. Double-click an exe in the `HA130TR` folder.
3. If a "Windows protected your PC" dialog appears, click **More info → Run anyway**. The exe is not code-signed, which is why Windows warns.

- **Port**: the logger and the rate check use `COM4` by default. If it can't be opened, they list the available ports and ask for another one (type `COM5` or just `5`).
- **Options**: to pass options, run the exe from a command prompt (for example `HA130TR-Logger.exe --port COM5 --unit N`) or add them to the end of a shortcut's target. The exe takes the same options as the Python version below.
- **Where files go**: CSV files are saved in `data\` next to the exe, and the viewer opens that folder. The sample data is already there.

### Option B: run with Python

```bash
pip install -r requirements.txt     # pyserial, matplotlib (works out of the box on Anaconda base)
```

| Run | Command |
|---|---|
| Logger | double-click `run_logger.bat`, or `python ha130tr_logger.py --port COM4` |
| Viewer | double-click `run_viewer.bat`, or `python data_viewer.py` |
| List ports | `python ha130tr_logger.py --list` |

> Sample data [`data/HA130TR_20261116_181509.csv`](data/HA130TR_20261116_181509.csv) is included, so you can try the viewer without the device.

## Device settings

RS232C **9600 bps, 8N1**, F-09 ID = `00` (Stream mode). The device does not send units, so pass `--unit` to match its F-13 setting (default `kgf`).

## CSV format

```csv
Timestamp,Interval_ms,Torque_kgf,RPM
2026-11-16 18:15:10.459,,-2.5,5.0
2026-11-16 18:15:10.523,64,-2.5,5.0
```

Saved as UTF-8 with BOM so Excel opens it cleanly. Samples arrive about every 66 ms (≈15 Hz).

## Docs (Korean)

[Logger](docs/ha130tr_logger.md) · [Viewer](docs/data_viewer.md) · [Rate check](docs/check_rate.md)

## Building the exe

Run `tools\build_exe.bat`. It needs Python 3.10+ from python.org (the `py` launcher), creates its own `.venv-build`, and builds `dist\HA130TR\` (about 100 MB) with PyInstaller. Copy that whole folder to use it.

## License

- The source code is released under the [MIT License](LICENSE) (Copyright (c) 2026 KimTeddy).
- The Windows release also contains third-party software under its own licenses: the Python runtime (with Tcl/Tk), Matplotlib, NumPy, Pillow, pySerial and their dependencies.
  See [licenses/THIRD_PARTY_NOTICES.md](licenses/THIRD_PARTY_NOTICES.md); the same files are included in the release zip.
- This is an unofficial tool. It is not made or endorsed by the manufacturer of the HA-130TR, and no manufacturer documents are included.
