"""База SQLite и регистрация одной попытки."""
import math
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TABLES = ['team', 'athlete', 'discipline', 'competition', 'start', 'result', 'journal']


def connect(filename=':memory:'):
    db = sqlite3.connect(filename)
    schema = (ROOT / 'schema.sql').read_text(encoding='utf-8')
    db.executescript(schema)  # схема включает PRAGMA foreign_keys = ON
    return db


def read_queries():
    # Каждая операция в queries.sql заканчивается точкой с запятой.
    text = (ROOT / 'queries.sql').read_text(encoding='utf-8')
    queries = {}
    for number, sql in enumerate(text.split(';'), 1):
        if sql.strip():
            queries[number] = sql.strip()
    return queries


QUERIES = read_queries()


def snapshot(db):
    """Фиксированный порядок строк нужен для сравнения двух состояний."""
    state = {}
    for table in TABLES:
        state[table] = db.execute(f'SELECT * FROM {table} ORDER BY 1, 2').fetchall()
    return state


def clean(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError('Ожидалась непустая строка')
    return text.strip()


def check_attempt(db, start, attempt, mark, unit):
    sql = '''SELECT unit, limit_n FROM start JOIN discipline USING(code)
             WHERE start_id = ?'''
    rules = db.execute(sql, (start,)).fetchone()
    if rules is None:
        raise ValueError('Старт не найден')
    expected_unit, limit = rules
    if unit != expected_unit:
        raise ValueError(f'Неверная единица, ожидается «{expected_unit}»')
    if type(attempt) is not int or not 1 <= attempt <= limit:
        raise ValueError(f'Номер попытки вне диапазона 1–{limit}')
    # Незачёт передаётся как None. Зачтённый результат всегда положителен.
    if mark is not None:
        if type(mark) not in (int, float) or mark <= 0 or not math.isfinite(mark):
            raise ValueError('Нужно положительное конечное число или null')


def insert_attempt(db, start, attempt, mark, judge, fail=False):
    """Две вставки внутри уже открытой транзакции."""
    params = dict(start=start, attempt=attempt, mark=mark, judge=clean(judge))
    db.execute(QUERIES[11], params)
    if fail:
        raise RuntimeError('Контрольный сбой после записи результата')
    db.execute(QUERIES[12], params)


def register(db, start, attempt, mark, unit, judge, fail=False):
    # При выходе без ошибки with db фиксирует обе строки. При исключении отменяет их.
    with db:
        db.execute('BEGIN IMMEDIATE')
        start = clean(start)
        check_attempt(db, start, attempt, mark, clean(unit))
        insert_attempt(db, start, attempt, mark, judge, fail)
