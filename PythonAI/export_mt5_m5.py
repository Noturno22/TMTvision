from datetime import datetime
from pathlib import Path

import MetaTrader5 as mt5
import numpy as np

SYMBOL = "XAUUSDm"
TIMEFRAME = mt5.TIMEFRAME_M5
START = datetime(2025, 7, 1)
OUT = Path(__file__).resolve().parent.parent / "Backtests" / "Data" / "XAUUSD_M5.csv"


def main() -> None:
    if not mt5.initialize():
        raise SystemExit(f"init fail: {mt5.last_error()}")

    end = datetime.now()
    frames = []
    y, m = START.year, START.month
    while (y, m) <= (end.year, end.month):
        s = datetime(y, m, 1)
        nm = m + 1
        ny = y
        if nm > 12:
            nm = 1
            ny += 1
        e = min(datetime(ny, nm, 1), end)
        if s < end:
            rr = mt5.copy_rates_range(SYMBOL, TIMEFRAME, s, e)
            if rr is not None and len(rr):
                frames.append(rr)
        y, m = ny, nm

    if not frames:
        raise SystemExit("no bars fetched")

    data = np.concatenate(frames)
    order = np.argsort(data["time"], kind="stable")
    data = data[order]
    _, idx = np.unique(data["time"], return_index=True)
    data = data[idx]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write("DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD\n")
        for row in data:
            t = datetime.fromtimestamp(int(row["time"]))
            tick = int(row["tick_volume"]) or 1
            line = (
                f"{t.strftime('%Y.%m.%d')},{t.strftime('%H:%M')},"
                f"{row['open']},{row['high']},{row['low']},{row['close']},"
                f"{tick},{tick},{int(row['spread'])}\n"
            )
            f.write(line)

    print(
        f"bars={len(data)} "
        f"from={datetime.fromtimestamp(int(data[0]['time']))} "
        f"to={datetime.fromtimestamp(int(data[-1]['time']))}"
    )
    print(f"written={OUT}")
    mt5.shutdown()


if __name__ == "__main__":
    main()
