import datetime as dt


def parse_mt5_time(date_str: str, time_str: str) -> dt.datetime:
    return dt.datetime.strptime(f"{date_str} {time_str}", "%Y.%m.%d %H:%M")