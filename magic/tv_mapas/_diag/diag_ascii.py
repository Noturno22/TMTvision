import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
import cv2

ws = Path(r"C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5")
root = ws / "magic/tv_mapas/teste_bigmap"
chart = cv2.imread(str(root / "tv_20261229_161603_teste_bigmap_chart.png"))

def ascii_crop(img, x0, x1, y0, y1, step_x=1, step_y=2):
    print(f"--- ASCII x={x0}..{x1} y={y0}..{y1} (step {step_x},{step_y}) ---")
    hdr = "     " + "".join(str((x // 10) % 10) if x % 10 == 0 else " " for x in range(x0, x1, step_x))
    hdr2 = "     " + "".join(str(x % 10) for x in range(x0, x1, step_x))
    print(hdr); print(hdr2)
    for y in range(y0, y1, step_y):
        row = []
        for x in range(x0, x1, step_x):
            b, g, r = [int(v) for v in img[y, x]]
            mx, mn = max(b, g, r), min(b, g, r)
            if r - g > 60 and r > 130:
                ch = "R"
            elif r - b > 60 and r > 130:
                ch = "r"
            elif mx < 80:
                ch = "#"
            elif mx < 160:
                ch = "+"
            elif mx < 225:
                ch = "."
            elif mn < 240:
                ch = ","
            else:
                ch = " "
            row.append(ch)
        print(f"{y:4d} " + "".join(row))

# Full overview ASCII (coarse 2px x, 4px y) of plot region x=50..982, y=40..412 -> 466 chars too wide; split into left/mid/right
for (xa, xb) in [(50, 290), (290, 530), (530, 770), (770, 982)]:
    ascii_crop(chart, xa, xb, 40, 412, step_x=2, step_y=6)
