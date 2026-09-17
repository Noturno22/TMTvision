from dataclasses import dataclass

BUFFER_SL = 0.25
MIN_RR = 1.5


@dataclass
class ExitModel:
    direction: str
    entry: float
    sl: float
    tp: float
    rr: float
    accept: bool


def build_exit(direction, entry, zone_top, zone_bottom, sl_level, atr5, target_swings, min_rr: float = MIN_RR):
    result = ExitModel(direction=direction, entry=entry, sl=0.0, tp=0.0, rr=0.0, accept=False)
    if direction == "long":
        if sl_level >= zone_bottom:
            return result
        sl = sl_level - BUFFER_SL * atr5
        if sl >= entry:
            return result
        risk = entry - sl
        tp_floor = entry + min_rr * risk
        cands = sorted(s for s in target_swings if s > entry and s >= tp_floor)
        tp = cands[0] if cands else tp_floor
        rr = (tp - entry) / risk
        return ExitModel("long", entry, sl, tp, rr, rr >= min_rr)
    if sl_level <= zone_top:
        return result
    sl = sl_level + BUFFER_SL * atr5
    if sl <= entry:
        return result
    risk = sl - entry
    tp_floor = entry - min_rr * risk
    cands = sorted((s for s in target_swings if s < entry and s <= tp_floor), reverse=True)
    tp = cands[0] if cands else tp_floor
    rr = (entry - tp) / risk
    return ExitModel("short", entry, sl, tp, rr, rr >= min_rr)