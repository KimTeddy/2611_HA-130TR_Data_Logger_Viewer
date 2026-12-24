# ha130tr_logger.py — HA-130TR 시리얼 CSV 로거 (창에서 연결 + 기록 시작/종료 + 실시간 그래프)

> 이 문서는 이 프로젝트를 처음 보는 개발자를 위한 설명이다.
> 코드만 봐서는 알 수 없는 **배경, 실측 사실, 설계 이유, 함정**을 중심으로 적었다.
> 짝 문서: [check_rate.md](check_rate.md) (수신 주기 측정), [data_viewer.md](data_viewer.md) (기록 데이터 뷰어)
> 화면 각 부분의 사용법은 [README](../README.md#화면-설명) 의 번호 설명에 있다.

## 1. 무엇을 하는 프로그램인가

해암이엔지(HAIAM) **HA-130TR** 디지털 인디케이터(토크/RPM 표시기)의 RS232C 출력을
USB-시리얼 변환기(이 PC에서는 **COM4**)로 받아서

1. 창 위쪽에서 **포트를 골라 연결**하면, 연결해 있는 동안 계속 **실시간 그래프**(Torque / RPM 2단)를 보여 주고
2. **[기록 시작] \~ [기록 종료] 동안만** 한 사이클(S1 + S2)당 한 행씩 CSV로 저장한다.
   프로그램을 끄지 않고 **여러 번 기록**할 수 있고, 기록마다 새 파일이 생긴다.
3. 파일명 끝에 붙일 **접미사**를 입력 칸에서 받는다(비어 있으면 안 붙임, 있으면 `_접미사`).

창 없이 바로 기록하는 **콘솔 기록 모드**(`--no-plot`, 배포판은 `HA130TR-LoggerCLI.exe`)도 있다.

## 2. 장비와 통신 프로토콜 (매뉴얼 근거)

출처: `HA-130TR,130DW,230AT-통합메뉴얼.pdf` 10장 "Option-02 (RS232C)".

| 항목 | 값 |
|---|---|
| 통신 | 8N1, 패리티 없음, 2400/4800/**9600** bps (장비 F-10, 기본 9600) |
| 모드 | 장비 F-09 ID = **00 → Stream mode**(상시 송신, 현재 사용). 01\~32 → Command mode(PC가 `ID01P` 등으로 요청) |
| 한 줄 | 16 bytes 고정: `S1,NT,-00001.4\r\n` |
| 채널 | `S1` = CH1 = **Torque**, `S2` = CH2 = **RPM** (HA-130TR 기준) |
| `,NT,` | 매뉴얼상 **고정문자**. 상태값이 아니다 → CSV에 저장하지 않음 |
| 값 | 부호 포함 8 bytes. 소수점 자리는 장비 F-01 설정(기본 1자리) |
| 단위 | 장비는 단위를 **보내지 않음**. 장비 F-13 설정과 로거의 토크 단위(기본 N.m)를 사람이 맞춰야 함 |

매뉴얼에는 Stream mode의 **송신 주기가 나와 있지 않다** → [check_rate.py](../check_rate.py)로 실측했다:

- S1, S2 각각 **약 66 ms 주기 (15.15 Hz)**. 줄 단위로는 S1, S2가 번갈아 약 33 ms 간격.
- 개별 간격이 **64 ms 또는 80 ms로만** 나온다(16 ms 차이). 이건 장비 지터가 아니라
  **USB-시리얼 변환기의 latency timer(16 ms) 양자화**다. 그래서 CSV 타임스탬프에는 ±16 ms 오차가 있다.
  타임스탬프를 더 정밀하게 하려면 장치관리자 → COM4 → 고급 → Latency Timer를 1 ms로 낮춘다(FTDI 칩일 때만).
- 9600 bps에서 회선 사용률은 약 50%. **2400 bps로 낮추면 현재 주기를 못 따라간다**(한 줄 67 ms).
- 장비 F-03 Display filter(기본 1/4초 평균)가 전송값에도 적용되는지는 **확인되지 않았다**.

## 3. 실행

```
run_logger.bat                                     # 더블클릭 (처음 한 번 .venv 를 만들고 패키지 설치)
python ha130tr_logger.py                           # 창: 포트를 고르고 [연결]
python ha130tr_logger.py --port COM4               # 시작하면서 COM4 에 연결
python ha130tr_logger.py --sim                     # 가상 장비(SIM)로 바로 연결 (장비 없이 연습)
python ha130tr_logger.py --no-plot --suffix A      # 창 없이 바로 기록, Ctrl+C로 저장 후 종료
python ha130tr_logger.py --no-plot --sim           # 콘솔 기록 모드를 가상 장비로
python ha130tr_logger.py --list                    # 포트 목록
```

배포판은 `HA130TR-Logger.exe`(창) 와 `HA130TR-LoggerCLI.exe`(콘솔 기록 모드) 로 나뉜다.
창 exe 에는 콘솔이 없어서 `--no-plot` 이 보이지 않게 기록만 계속하게 되므로, 창 exe 에 `--no-plot`/`--list` 를 주면
LoggerCLI 를 쓰라는 안내 창만 띄우고 끝낸다(`ha130tr_logger.py`).

| 옵션 | 설명 |
|---|---|
| `--port COM4` | 창: 시작하면서 이 포트에 연결(목록에 없으면 연결하지 않고 이벤트 로그에 오류). 콘솔: 기록할 포트(기본 COM4) |
| `--baud 9600` | 통신 속도(2400/4800/9600만 허용). 창에서는 통신 속도 칸의 초기값 |
| `--parity N` / `--databits 8` / `--stopbits 1` | 장비가 8N1 고정이라 창에는 칸이 없고 옵션으로만 바꾼다 |
| `--unit N.m` | Torque 단위 이름(N.m, kgf, N, lb, kgcm2, bar, MPa, 기본 N.m — `receiver.DEFAULT_UNIT`). CSV 열 이름과 그래프 축에 붙음. 창은 마지막으로 고른 단위를 기억 |
| `--outdir` | 저장 폴더 (기본: 창은 마지막으로 고른 폴더, 처음에는 프로그램 옆 `data`. exe 로 실행하면 exe 옆 `data`) |
| `--suffix 텍스트` | 창: 접미사 입력 칸 초기값. 콘솔: 그대로 파일명에 사용 |
| `--window 30` | 그래프 표시 구간 초기값(초, 5\~600) |
| `--sim` | 창: 가상 장비(SIM)에 바로 연결. SIM 은 이 옵션 없이도 포트 목록 맨 끝에 항상 있다. 콘솔: SIM 에서 기록(`--port SIM` 과 같음) |
| `--lang ko\|en` | 화면 언어 (기본: 마지막으로 고른 언어, 처음에는 한국어) |
| `--no-plot` | 콘솔 기록 모드: 창 없이 **시작하자마자 기록**(파일 1개), Ctrl+C로 저장 후 종료 |
| `--raw` | 콘솔 기록 모드: 수신 원본 줄도 출력 |
| `--list` | COM 포트 목록 |
| `--quit-after N` | 창: N초 후 저절로 닫힘(동작 확인용). 이때는 사용자 설정을 저장하지 않는다 |
| `--version` | 버전 출력 |

**Tera Term 등이 COM4를 잡고 있으면 열 수 없다.**
- 창: [연결]이 실패하면 이벤트 로그에 오류와 "다른 프로그램이 포트를 쓰고 있으면 먼저 닫아 주세요"를 남기고 연결 안 됨 상태로 둔다.
- 콘솔: 사용 가능한 포트를 보여 주고 다른 포트를 입력받는다(`COM5` 또는 `5`, 빈 입력이면 종료).
  입력을 받을 수 없으면(리다이렉트 등) 바로 종료한다.
  exe 를 더블클릭해 콘솔을 혼자 쓰는 경우(`GetConsoleProcessList` 가 1)에는 끝나기 전에 Enter 를 기다려 메시지를 읽을 수 있게 한다.

### 창 동작

화면 구성은 README의 로거 캡처와 ①\~⑫ 설명을 볼 것. 코드에서 알아 둘 동작:

- **연결 중에는 포트·통신 속도 칸이 잠긴다.** 토크 단위는 **기록 중에만** 잠긴다(CSV 열 이름이 기록 시작 때 정해지므로).
- 기록 중에는 **접미사 칸과 [변경…](저장 폴더)이 잠긴다**(파일명이 기록 시작 시점에 고정되므로). 접미사 칸에서 **Enter = 기록 시작**.
- **단축키 F5 = 기록 시작, F6 = 기록 종료**(`START_KEY`, `STOP_KEY`, 창 단위 `QShortcut`이라 어느 칸에 있어도 동작).
  일부러 서로 다른 키로 했다: 하나의 키로 켜고 끄면 두 번 눌렀을 때 방금 시작한 기록이 끝나 버린다.
  버튼은 지금처럼 시작/종료를 번갈아 하고, Enter와 F5는 시작만, F6은 종료만 한다(이미 그 상태면 아무것도 안 함).
  연결 전에 F5를 누르면 상태 줄에 "장비에 연결하면 기록할 수 있습니다.".
- **기록 중에 연결 해제나 창 닫기**를 하면 "기록을 종료(저장)하고 …할까요?" 확인 → 예: 저장 후 진행, 아니요(기본): 계속 기록.
- LED: 초록 = 수신 중(최근 50 사이클 평균으로 Hz 표시), 노랑 = 연결 직후 데이터 기다리는 중 또는 2초(`NO_DATA_SEC`) 넘게 수신 없음,
  빨강 = 포트 오류로 끊김(1초마다 다시 연결 시도), 회색 = 연결 안 됨.
- 현재 값은 2초 넘게 수신이 없으면 회색으로 바뀐다. 형식이 맞지 않는 줄이 있으면 받은 사이클 옆에 `형식 오류 N줄`.
- **[뷰어로 열기]**: exe 로 실행 중이면 옆의 `HA130TR-Viewer.exe <파일>`, 아니면 `pythonw data_viewer.py <파일>`을 따로 띄운다(`viewer_command`).
- **가상 장비(SIM)**: ENCoS 도구처럼 포트 목록 맨 끝에 항상 둔다. 실제 포트가 없으면 "포트 없음 — USB 변환기를 꽂고 ↻" 안내가
  첫 항목(기본 선택)이 되고 SIM 은 그 다음 — 가상 장비에 모르고 연결해 가짜 데이터를 기록하지 않게.
  같은 이유로 SIM 에 연결하면 상태 글이 "가상 장비 · 수신 중 · 15.2 Hz" 가 된다. CSV 자체에는 표시가 없다.
- 창 크기·나눔 위치, 마지막 포트(SIM 제외)·속도·단위·접미사·표시 구간·저장 폴더는 종료할 때 저장한다(6장 설정).

## 4. 출력 CSV

파일명: `data/HA130TR_YYYYMMDD_HHMMSS[_접미사].csv` — 시각은 **[기록 시작]을 누른 시각**.
- 접미사는 `clean_suffix()`로 정리: 앞뒤 공백 제거, Windows 금지 문자 `\ / : * ? " < > |`와 제어문자는 `_`로,
  끝의 마침표/공백 제거, 최대 80자. 정리 후 비어 있으면 접미사 없음. 한글·공백·괄호는 그대로 허용.
- 같은 이름이 이미 있으면 `... (2).csv`, `(3)`…을 붙인다(`unique_path`). 파일은 `open(..., "x")`로 열어 **절대 덮어쓰지 않음**.

UTF-8 BOM(Excel에서 한글 깨짐 없음):

```
Timestamp,Interval_ms,Torque_N.m,RPM
2026-11-16 17:40:57.696,,-1.3,0.0
2026-11-16 17:40:57.760,64,-1.3,0.0
```

- `Timestamp`: 사이클 첫 줄(S1) **PC 수신 시각** (장비 시각 아님).
- `Interval_ms`: 같은 파일 안에서 직전 행과의 간격. **각 기록의 첫 행은 빈칸**. **2000 ms(`GAP_MS`) 초과 = 수신 끊김 구간**(재연결 등).
- 값이 빠진 채널은 빈칸.
- [기록 시작] 이전에 시작된 사이클은 넣지 않는다(`t < started`면 무시) → 첫 행은 항상 시작 이후의 완전한 사이클.
- 행마다 `flush()` → 프로그램이 비정상 종료돼도 그때까지 데이터는 남는다(강제 종료로 확인).
- 크기: 한 행 약 40 bytes → 1시간 ≈ 2.2 MB, 24시간 ≈ 52 MB / 131만 행.
  **Excel은 약 104만 행(≈19시간)까지만 연다** (데이터 자체는 파일에 다 있음).
- **구 형식**: 초기 버전은 `Timestamp,Interval_ms,S1_Status,S1_Value,S2_Status,S2_Value`였다.
  `data/`에 이 형식 파일이 남아 있을 수 있고, 뷰어는 둘 다 읽는다.

## 5. 구조

v0.2.0 에서 Tkinter + matplotlib 단일 파일을 **`ha130tr` 패키지 + PySide6(Qt) + pyqtgraph** 로 나눴다.
수신·기록·분석은 Qt 없이 동작해서 콘솔 기록 모드와 테스트에서 그대로 쓴다.

```
ha130tr_logger.py        # 진입점: --no-plot / --list 이면 ha130tr.cli, 아니면 ha130tr.gui.logger_window
ha130tr/
 ├─ __init__.py          # __version__ (버전은 여기 한 곳), APP_DIR(exe 폴더 또는 저장소 폴더), DEFAULT_DATA_DIR
 ├─ receiver.py          # PortSettings(포트 설정·열기), Receiver(파싱 → 사이클 조립 → 기록 → 그래프 버퍼), read_loop(수신 스레드)
 ├─ recorder.py          # Recorder(CSV 파일 1개의 수명: start / write / stop → 요약), 파일명(clean_suffix, unique_path), GAP_MS
 ├─ sim.py               # SimSerial: 가상 장비 (포트 이름 "SIM")
 ├─ events.py            # EventLog: 이벤트 기록 (창의 이벤트 로그, 콘솔 출력, logging 공용)
 ├─ i18n.py, i18n_en.py  # tr("한국어 원문") → 영어 사전
 ├─ cli.py               # 콘솔 기록 모드
 ├─ console.py           # 콘솔 도우미 (포트 다시 묻기, exe 더블클릭 시 Enter 대기, 출력 인코딩)
 ├─ logdata.py           # 뷰어용 CSV 읽기·구간 분석 (data_viewer.md)
 └─ gui/
     ├─ app.py           # QApplication, 로그 파일, 설정(QSettings), 처리되지 않은 예외
     ├─ widgets.py       # 공용 위젯 (LED, 큰 숫자, 언어 선택, 이벤트 로그, 예/아니요 대화상자)
     ├─ icon.py          # 창 아이콘 그리기 (exe 아이콘 파일은 tools/make_icon.py 가 같은 그림으로 생성)
     ├─ logger_window.py # 로거 창
     └─ viewer_window.py # 뷰어 창
```

### 로거 창 (`gui/logger_window.py`)

```
LoggerController (QObject)   # 장비 연결 + 기록. 창과 따로 있어서 언어를 바꿔 창을 다시 만들어도 연결·기록이 이어진다
 ├─ EventLog, Recorder, Receiver
 ├─ connect_port(ps)          # 포트를 열고 수신 스레드(read_loop) 시작
 ├─ disconnect_port()         # 기록 중이면 저장, stop 신호 → join
 ├─ start_recording(suffix) / stop_recording()   # segments(그래프 빨간 배경), last_summary
 └─ 50 ms 타이머              # 새 이벤트를 eventsArrived 로 알림, 수신 스레드가 죽었으면 연결 해제로
LoggerWindow (QMainWindow)    # 50 ms 타이머(_tick)로 화면 갱신
 ├─ ConnectionBar             # 포트 / 속도 / 단위 / [연결] / LED
 ├─ CurrentPanel, RecordPanel, LastPanel   # 왼쪽 (세로 스크롤)
 ├─ LivePlotPanel             # pyqtgraph 2단 그래프
 └─ LogPanel                  # 이벤트 로그
```

- **스레드**: 창 모드에서 `read_loop`는 데몬 스레드(`serial-rx`), Qt는 메인 스레드. 수신 스레드는 위젯을 만지지 않고,
  화면은 타이머로 `Receiver`/`Recorder` 상태와 `EventLog`를 읽기만 한다.
  콘솔 모드는 `read_loop`를 메인 스레드에서 직접 돈다(Ctrl+C → KeyboardInterrupt → `finally`에서 `recorder.stop()`).
- **Recorder.lock**: 수신 스레드의 `write`와 화면 스레드의 `start/stop`이 겹치지 않게 보호. 기록 상태(`active`)는 `f is not None` 하나로 판단.
- **그래프 데이터**: `Receiver.plot_t/plot_v`(deque, 최대 12000점 ≈ 13분, 최대 표시 구간 600 s를 채움)는 `Receiver.lock`으로 보호,
  `arrays()`로 numpy 복사본만 읽는다.
- **주기 통계가 두 종류**: `Receiver.recent`(화면용 최근 50개, 기록 여부 무관)와 `Recorder`의 누적 통계(파일별 요약).
- **언어 변경**: `set_language` 후 `QTimer.singleShot(0, _rebuild)` — 콤보박스 시그널 처리가 끝난 뒤 새 창을 만들고
  `_take_state_from`으로 창 위치, 나눔 위치, 포트 선택, 접미사, 마지막 기록, 그래프 보기, 이벤트 로그를 넘긴 다음 옛 창을 닫는다.
  옛 창은 `_replaced`라서 닫을 때 확인·저장·연결 해제를 하지 않는다.
  창을 다시 만드는 동안(\~0.2 s) 메인 스레드가 GIL을 잡고 있어 그 순간 받은 사이클의 타임스탬프가 밀릴 수 있다(실측 1회, 최대 169 ms).
  데이터는 시리얼 버퍼에 쌓였다가 읽히므로 빠지지 않는다.
- **처리되지 않은 예외**(`app.install_excepthook`): 로그 파일에 남기고 이벤트 로그에 오류 한 줄, 프로그램은 계속 돈다. 수신 스레드 예외도 같은 경로.
- 이전 버전(v0.1.0)은 Tk 창 + matplotlib 그림이었다. v0.2.0에서 ENCoS 모터 시험 도구와 같은 PySide6 + pyqtgraph 화면 구성으로 바꾸면서
  창 안에서 포트 연결, 한국어/English 전환, 이벤트 로그를 넣었다.

### 사이클 조립 규칙 (`Receiver.process_line`)
- 정규식 `^S(\d),NT,([+-]?\d+(\.\d+)?)$` (공백 허용, 대소문자 무시).
- S1이 오면 새 사이클 시작, S2(`LAST_CH`)가 오면 사이클 확정 → `recorder.write`(기록 중일 때만 실제 기록).
- 같은 채널이 사이클 안에서 다시 오면(줄 누락) 이전 사이클을 먼저 처리 → 빈칸 있는 행이 생김.
- **동기화(`synced`)**: 연결/재연결 직후(`link_up`) S2부터 받으면 첫 S1까지 버린다. 안 그러면 S2만 있는
  반쪽 행이 생겨 첫 주기가 \~33 ms로 왜곡된다(실제로 발생했던 버그).
- 연결/재연결 직후 **첫 줄 조각은 버린다**(줄 중간부터 받기 때문).
- [기록 종료] 시점에 조립 중이던 사이클은 그 파일에 들어가지 않는다.
- 줄 구분자는 CR / LF / CRLF 모두 허용(실제 장비는 CRLF). 구분자 없이 1024 bytes가 쌓이면 버린다.

### 안정성 기능
- **자동 재연결**: 연결한 뒤 `SerialException/OSError` → 1초(`RECONNECT_SEC`)마다 다시 열기. 기록 중이었다면 **같은 CSV에 이어서** 기록.
  끊긴 시간은 다음 행의 `Interval_ms`에 그대로 남는다. 실제 USB 분리로 동작 확인됨(v0.1.0, 7\~16 s 끊김 후 정상 이어짐).
- **처음 연결**이 실패하면 다시 시도하지 않는다(설정 오류일 가능성이 높으므로). 창은 연결 안 됨 상태로, 콘솔은 다른 포트를 묻는다.
- **수신 없음 경고**: 2초(`NO_DATA_SEC`) 이상 유효한 줄이 없으면 이벤트 로그에 경고(장비 전원 / 케이블 / 통신 속도 / F-09 확인), 재개 시 알림.
- **주기 통계**는 누적 합/최소/최대만 유지(메모리 일정). 2초 초과 간격은 통계에서 제외하고 `gaps`로 따로 센다.
- 형식 불일치 경고는 처음 10개 + 이후 100개마다만 이벤트 로그에 남긴다(개수는 화면에 계속 표시).
- 수신 스레드가 예상하지 못한 예외로 끝나면 `read_loop`의 `finally`가 stop을 세우고, 컨트롤러가 이를 보고 연결 해제 상태로 바꾼다.

### 그래프 (`LivePlotPanel`)
- Torque와 RPM은 단위·스케일이 달라 **한 축에 겹치지 않고** 시간축을 공유하는 2단으로 그린다(이중 y축 금지).
- 색: Torque `#2a78d6`(파랑), RPM `#eb6834`(주황), 기록 표시 연한 빨강. 뷰어와 같은 팔레트. 아이콘도 같은 두 색.
- x축은 **연결해 있던 시간의 합**(`Receiver.elapsed()`): [연결] 하면 흐르고(`start_clock`), [연결 해제] 하면 멈춘다(`stop_clock`).
  그래서 연결 전이나 끊은 뒤에는 그래프가 흘러가지 않고, 처음 연결하면 0 s부터 채운다. 다시 연결하면 멈춘 시각부터 이어 그리되
  그 사이에 NaN 점을 넣어 선을 끊는다. 연결된 채 자동 재연결 중인 동안은 시계가 계속 흐른다(실제 끊김이 그래프에 빈 곳으로 보임).
  기록 구간은 `segments`([시작, 끝 또는 None])로 기억해
  `LinearRegionItem`(빨간 배경)으로 그린다. [지우기]는 그래프 데이터와 지난 구간 표시만 지우고 기록 중인 구간은 남긴다.
- 마우스: 휠 = 시간축 확대/축소, 끌기 = 시간축 이동. **세로축은 마우스로 바꾸지 않고** 항상 보이는 데이터에 맞춘다
  (`setMouseEnabled(y=False)`, `setAutoVisible(y=True)`, 최소 폭 `minYRange=1.0` — 값이 거의 일정할 때 잡음이 확대돼 보이지 않게).
- **실시간 따라가기**(`_follow`): 오른쪽 끝을 최신 데이터에 맞추고 표시 구간만큼 보여 준다. 처음에는 0 s부터 오른쪽으로 채운다.
  사용자가 휠/끌기로 바꾼 뒤 오른쪽 끝(최신)이 보이면 그 폭으로 계속 따라가고, 최신이 화면 밖이면 그 구간에 멈춘다.
  [▶ 실시간]은 멈춘 보기를 풀고, 표시 구간을 바꿔도 다시 따라간다. 일시정지는 멈춘 순간까지의 데이터만 그린다(수신·기록은 계속).
- 2초 넘게 끊긴 곳에는 NaN을 넣어 선을 끊는다(`with_gaps`, `connect="finite"`).
- `setClipToView` + `setDownsampling(mode="peak")`: 보이는 부분만, 화면 폭에 맞게 최소/최대를 남겨 줄여 그린다(순간 피크 보존).
- 왼쪽 축 폭을 64 px로 고정(`LEFT_AXIS_WIDTH`) — 축 숫자 길이가 다르면 위아래 그래프의 시간축이 어긋나기 때문.
- 축에 SI 접두어를 붙이지 않는다(`enableAutoSIPrefix(False)`, 값이 작을 때 `mkgf` 처럼 나오는 것 방지). 오른쪽 클릭 메뉴와 'A' 버튼은 끔.

## 6. 환경

- **Python 3.10 이상** + `requirements.txt` (pyserial, numpy, PySide6-Essentials, pyqtgraph).
  `run_logger.bat` / `run_viewer.bat` 은 `tools\setup_env.bat` 으로 프로젝트의 `.venv` 를 준비한다:
  `.venv` 가 없으면 uv → `py -3` → `python` 순으로 찾아 만들고, 패키지가 빠져 있으면 설치한다.
  다른 PC에서 만든 `.venv` 는 실행되지 않으므로(그 PC의 Python 경로를 가리킴) 지우고 다시 만들라고 알려 준다.
- v0.1.0까지 쓰던 Anaconda base에는 PySide6 / pyqtgraph 가 없어서 더 이상 기본 환경이 아니다.
  `.vscode/settings.json` 의 Conda 설정도 그 시절 것이다.
- `run_logger.bat` 은 창 모드면 `pythonw` 로 콘솔 없이 띄우고, `--no-plot`/`--list` 면 콘솔에서 `chcp 65001` 후 실행하고 끝나면 `pause`.
  venv의 `python.exe`는 **런처**라서 실제 Python이 자식 프로세스로 뜬다 → 테스트 시 PID로 창을 찾으면 안 된다.
- 콘솔 출력이 한글이다. `console.safe_console_output()`이 출력할 수 없는 글자를 `?`로 바꿔 죽지 않게 하지만,
  stdout을 리다이렉트할 때는 `PYTHONIOENCODING=utf-8`을 줄 것. Git Bash에서 `--list` 결과가 깨져 보이는 건 cp949 출력을 UTF-8로 읽어서다.
- **설정**: `QSettings("HA130TR", "DataLoggerViewer")` → 레지스트리 `HKCU\Software\HA130TR\DataLoggerViewer`.
  `language`(로거·뷰어 공용), `logger/*`(창 위치, 나눔, 포트, 속도, 단위, 접미사, 표시 구간, 저장 폴더), `viewer/*`.
  저장 폴더가 기본 폴더(프로그램 옆 `data`)면 빈칸으로 저장해서 프로그램 폴더를 옮겨도 따라간다.
  창 배치를 크게 바꾸면 `LoggerWindow.LAYOUT_VERSION`을 올린다(옛 창 위치·나눔 값을 버리고 기본 배치로).
- **로그 파일**: 프로그램 옆 `logs\logger.log` (2 MB × 4개 순환). 이벤트 로그 내용과 처리되지 않은 예외가 남는다.
  폴더에 쓸 수 없으면 파일 없이 동작한다.
- **exe 배포판**: `tools\build_exe.bat` 이 python.org Python(py 런처)으로 `.venv-build` 를 만들고 PyInstaller(`tools\ha130tr.spec`)로
  `dist\HA130TR\` 에 exe 4개를 만든다(로거, 뷰어, 콘솔 기록, 주기 측정; Qt 등 공용 파일은 `_internal\` 하나를 같이 씀).
  spec 에서 빼는 것: GPL 전용인 Qt Virtual Keyboard(와 이것만 쓰는 Qt Quick/Qml), 쓰지 않는 Qt 모듈,
  소프트웨어 OpenGL(`opengl32sw.dll`, 약 20 MB), Qt 번역 파일, pyqtgraph 색상표 데이터(CC BY 등 따로 된 라이선스, 쓰지 않음), Universal CRT.
  콘솔 exe 2개는 Qt·numpy를 불러오지 않는다.
  Qt 번역 파일을 빼므로 확인 창 버튼은 `widgets.ask_yes_no` / `show_message` 로 직접 만든다(`QMessageBox.question` 을 쓰면 한국어 화면에서도 "Yes/No").
  라이선스 고지(`licenses\`)와 예제 CSV를 exe 옆에 복사한다. 묶이는 패키지가 바뀌면 `licenses\THIRD_PARTY_NOTICES.md` 도 고칠 것.
- `.bat` 파일은 **ASCII + CRLF**여야 한다. UTF-8 한글/LF로 저장하면 cmd가 줄을 깨뜨려 실행에 실패한다.
  `.gitattributes`에 `*.bat text eol=crlf`.

## 7. 테스트 방법

- **로직(장비 불필요)**: `csv_name`/`clean_suffix`(빈칸, 공백만, 한글, 금지문자, 끝 마침표, 괄호),
  `unique_path` 중복 시 `(2)`, `(3)`, `Recorder`: 대기 중 write 무시 / 시작 전 사이클 무시 / 끊김 통계 / 두 번째 기록의 첫 Interval 빈칸 /
  기존 파일 덮어쓰기 거부(`FileExistsError`), 기록 중 `start` 거부(`RuntimeError`).
- **가상 장비**: `PortSettings("SIM", ...).open()`은 `SimSerial`을 돌려준다. 66 ms 주기로 `S1`/`S2` 줄을 33 ms 간격으로 만들고
  값은 40초 주기로 바뀌는 RPM과 그에 따른 토크 + 잡음. 창은 목록의 SIM 또는 `--sim`, 콘솔 기록 모드와 `check_rate.py` 는 `--sim`(= `--port SIM`)으로 장비 없이 전체 흐름을 돌릴 수 있다.
  실측: 3초 기록 → 44행, 평균 66.0 ms.
- **창 테스트**: `QT_QPA_PLATFORM=offscreen` 으로 화면에 띄우지 않고, 테스트 스크립트 안에서 `LoggerController`와 `LoggerWindow`를 직접 만들어
  `conn.select_port("SIM")` → `conn._toggle()`(연결) → `toggle_recording()` → `QApplication.processEvents()` 루프 → `toggle_recording()` →
  `_language_selected("en")`(창 다시 만들기) 순서로 진행하며 파일, 행 수, 넘겨받은 상태를 확인.
  기록 중 창 닫기처럼 확인 창이 뜨는 동작은 먼저 기록을 멈추거나, `QTimer`로 뜬 `QMessageBox`의 버튼을 눌러 준다.
- **exe 연기 시험**: `HA130TR-Logger.exe --sim --quit-after 4` (rc 0, `logs\logger.log`에 연결·수신 시작·연결 해제),
  `HA130TR-LoggerCLI.exe --version`.
- **README 캡처**: `.venv-build\Scripts\python -m tools.make_screenshots` — SIM에 연결해 기록하는 실제 창을 찍고 번호를 그린다.
- **번역**: `python -m tools.i18n_check` — `tr()`로 감싸지 않은 한글, 영어 사전에 없는 키, 자리표시자 불일치를 찾는다.
- **콘솔 모드 Ctrl+C**: Git Bash의 `timeout -s INT`는 Windows 프로그램에 Ctrl+C를 전달하지 못한다 → 프로세스가 COM4를 계속 잡는다.
  같은 프로세스 안에서 `_thread.interrupt_main()`으로 KeyboardInterrupt를 일으켜 저장·요약 출력을 확인했다.
  실제 명령줄 실행을 끝낼 때는 해당 프로세스만 찾아 종료(행마다 flush라 데이터는 남음).
- **재연결/수신없음**: 실제 Serial을 감싼 가짜 객체로 "3초 정상 → 3초 무응답 → 예외", `open_port`는 2회 실패 후 성공시켜
  `read_loop(open_port, ser, rx, stop, events)`를 직접 실행.
- 검증하지 못한 것: **v0.2.0 창을 실제 장비(COM4)에 연결한 시험**(가상 장비로만 확인), 실제 마우스 조작과 한글 IME 입력,
  수 시간 이상 장시간 실행.

## 8. 앞으로 손댈 때 참고

- 채널/열 정의는 `receiver.CHANNELS`(+ `LAST_CH`)와 `recorder.value_columns()` 두 곳. 순서가 같아야 한다.
- CSV 형식을 바꾸면 **`logdata.LogData`/`series_label`/`export`도 같이** 맞춰야 한다. 파일명 접미사는 뷰어와 무관(`*.csv` 전부 읽음).
- 끊김 기준 `GAP_MS`(2000 ms)는 `recorder.py` 한 곳에서 로거 통계, 화면 주기, 뷰어(선 끊기·끊김 횟수)가 같이 쓴다.
  수신 없음 경고 `NO_DATA_SEC`(2 s)는 `receiver.py`.
- 화면 글은 `tr("한국어 원문")`으로 감싸고 영어를 `i18n_en.py`에 넣은 뒤 `tools.i18n_check`로 확인한다.
  모듈 상수는 `N_()`로 표시만 하고 쓰는 곳에서 `tr()` — 언어를 바꾸면 창을 새로 만들기 때문.
- 창 모양을 바꾸면 `tools.make_screenshots`로 캡처를 다시 만들고, 번호 위치(`make_screenshots.py`의 표시 목록)와 README 번호 설명을 맞춘다.
- 후보 기능(미구현): Command mode 폴링, 일정 시간/행마다 파일 분할(Excel 행 제한 대응), 기록 중 메모 삽입.
