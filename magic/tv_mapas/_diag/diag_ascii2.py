import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
import cv2

ws = Path(r"C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5")
sys.path.insert(0, str(ws))
from VisionMap.python import tv_drawings_to_zonemap as conv

root = ws / "magic/tv_mapas/teste_bigmap"
chart = cv2.imread(str(root / "tv_20261229_161603_teste_bigmap_chart.png"))

def ascii_crop(img, x0, x1, y0, y1):
    print(f"--- 1:1 ASCII x={x0}..{x1} y={y0}..{y1} ---")
    print("     " + "".join(str((x // 10) % 10) if x % 10 == 0 else " " for x in range(x0, x1)))
    print("     " + "".join(str(x % 10) for x in range(x0, x1)))
    for y in range(y0, y1):
        row = []
        for x in range(x0, x1):
            b, g, r = [int(v) for v in img[y, x]]
            mx = max(b, g, r)
            if r - g > 60 and r > 130:
                ch = "R"
            elif mx < 90:
                ch = "#"
            elif mx < 170:
                ch = "+"
            elif mx < 230:
                ch = "."
            elif mx < 252:
                ch = ","
            else:
                ch = " "
            row.append(ch)
        print(f"{y:4d} " + "".join(row))

ascii_crop(chart, 300, 365, 300, 386)
ascii_crop(chart, 800, 865, 300, 386)

# Now find candle centers via column-wise dark runs inside pane x=56..910, y=90..385
gray = chart.astype(float).mean(axis=2)
# Remove horizontal lines: rows where many px are dark OR dashed pattern (row has > 120 non-white pixels in x=56..910)
nonw = (gray[:, 56:911] < 235)
row_counts = nonw.sum(axis=1)
h_rows = np.where(row_counts[90:385] > 130)[0] + 90
print("\nrows with >130 non-white px (H lines / diagonals / candle-dense):", h_rows.tolist())
