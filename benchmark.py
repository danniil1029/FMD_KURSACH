"""Проверка индекса на отдельной базе из 20 000 соревнований."""
import sqlite3
import sys
from contextlib import closing
from datetime import date, timedelta
from statistics import median
from time import perf_counter_ns

from database import connect, QUERIES


def measure(db, params, expected):
    sql = QUERIES[1]
    plan = db.execute('EXPLAIN QUERY PLAN ' + sql, params).fetchall()
    db.execute(sql, params).fetchall()  # прогрев не входит в семь измерений
    times = []
    for _ in range(7):
        begin = perf_counter_ns()
        rows = db.execute(sql, params).fetchall()
        elapsed = perf_counter_ns() - begin
        times.append(elapsed / 1_000_000)  # наносекунды в миллисекунды
        if rows != expected:
            raise ValueError('Ответ SQL отличается от расчёта на Python')
    return dict(plan=plan, ms=times, median_ms=median(times))


def benchmark():
    params = dict(since='2026-05-01', until='2026-05-07')
    calendar = []
    expected = []
    # На каждую из 1000 дат приходится 20 соревнований.
    for i in range(20000):
        code = f'C{i:05}'
        day = (date(2025, 1, 1) + timedelta(days=i % 1000)).isoformat()
        calendar.append((code, f'Турнир {i}', day))
        if params['since'] <= day <= params['until']:
            expected.append((code, day))
    # SQL сортирует по дате, затем по коду. Проверяем и значения, и порядок.
    expected.sort(key=lambda row: (row[1], row[0]))

    with closing(connect()) as db:
        db.execute('DROP INDEX ix_day')
        db.executemany('INSERT INTO competition VALUES (?,?,?)', calendar)
        db.commit()
        before = measure(db, params, expected)
        db.execute('CREATE INDEX ix_day ON competition(day, meet_id)')
        after = measure(db, params, expected)

    return dict(python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                size=len(calendar), params=params, before=before, after=after,
                equal=True, count=len(expected))
