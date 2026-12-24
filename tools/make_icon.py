"""exe 아이콘(assets/ha130tr.ico) 생성. Pillow 필요 (matplotlib 설치 시 함께 설치됨)

    .venv-build\\Scripts\\python.exe tools\\make_icon.py
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "ha130tr.ico"

S = 1024                                    # 크게 그린 뒤 줄여서 가장자리를 부드럽게
BG, GRID = "#1f2a37", "#3a4757"
TORQUE, RPM = "#2a78d6", "#eb6834"          # 로거/뷰어 그래프와 같은 색


def wave(y0, amp, freq, phase):
    pts = []
    for i in range(41):
        x = 150 + (S - 300) * i / 40
        pts.append((x, y0 + amp * math.sin(freq * i / 40 * 2 * math.pi + phase)))
    return pts


def main():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((40, 40, S - 40, S - 40), radius=190, fill=BG)
    for y in (330, 512, 694):
        d.line((150, y, S - 150, y), fill=GRID, width=14)
    d.line(wave(400, 120, 1.5, 0.0), fill=TORQUE, width=64, joint="curve")
    d.line(wave(640, 90, 1.0, 1.2), fill=RPM, width=64, joint="curve")
    OUT.parent.mkdir(exist_ok=True)
    img.save(OUT, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
