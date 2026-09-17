import pandas as pd


def oos_chunks(df: pd.DataFrame, chunk_days: int, warmup_days: int) -> list:
    if chunk_days <= warmup_days:
        raise ValueError("chunk_days must exceed warmup_days")
    start = df.index.min()
    chunks = []
    i = 0
    while True:
        chunk_start = start + pd.Timedelta(days=chunk_days * i)
        oos_start = chunk_start + pd.Timedelta(days=warmup_days)
        oos_end = chunk_start + pd.Timedelta(days=chunk_days)
        seg = df[(df.index >= oos_start) & (df.index < oos_end)]
        if seg.empty:
            break
        warm = df[(df.index >= chunk_start) & (df.index < oos_start)]
        chunks.append((warm, seg))
        i += 1
    return chunks