from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time, timedelta

from app.utils.dt import now_local


@dataclass(frozen=True)
class DaySchedule:
    start_hour: int
    end_hour: int  # конец рабочего времени (не слот)
    step_hours: int = 1


def schedule_for_day(d: date) -> DaySchedule:
    # weekday(): 0=Mon ... 6=Sun
    if d.weekday() < 5:  # будни
        return DaySchedule(start_hour=10, end_hour=18)
    return DaySchedule(start_hour=12, end_hour=17)  # выходные


def slots_for_day(d: date) -> list[time]:
    sch = schedule_for_day(d)
    slots: list[time] = []
    hour = sch.start_hour
    while hour < sch.end_hour:
        slots.append(time(hour=hour, minute=0))
        hour += sch.step_hours
    return slots


def filter_past_slots_for_today(d: date, times: list[time]) -> list[time]:
    nl = now_local()
    if d != nl.date():
        return times

    # показываем только слоты "после текущего времени", округляя вверх до часа
    cutoff = (nl.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)).time()
    return [t for t in times if t >= cutoff]
