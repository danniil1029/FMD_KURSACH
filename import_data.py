"""Чтение двух источников, проверка записей и обратная выгрузка."""
import csv
import json
import sqlite3
from datetime import date

from database import TABLES, check_attempt, clean, insert_attempt

COLUMNS = ['bib', 'full_name', 'group', 'club', 'club_name']
KEYS = {'team': 'team_id', 'athlete': 'athlete_id', 'discipline': 'code',
        'competition': 'meet_id', 'start': 'start_id'}


class ConflictError(Exception):
    """Один ключ соответствует двум разным записям. Загрузка отменяется."""


def read_files(folder):
    with (folder / 'athletes.csv').open(encoding='utf-8-sig', newline='') as file:
        reader = csv.DictReader(file, strict=True)
        if reader.fieldnames != COLUMNS:
            raise ValueError('Неверный заголовок athletes.csv')
        people = list(reader)
    data = json.loads((folder / 'protocol.json').read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict):
        raise ValueError('Ожидался объект JSON')
    # Порядок важен: сначала справочники, затем старты и результаты.
    parts = {'athletes.csv': people}
    for name in ['events', 'meets', 'starts', 'results']:
        if not isinstance(data.get(name), list):
            raise ValueError(f'В protocol.json нужен массив {name}')
        parts[name] = data[name]
    return parts


def save_item(db, table, values):
    """Код справочника стоит первым. Имена таблиц и полей задаёт программа."""
    key = KEYS[table]
    sql = f'SELECT * FROM {table} WHERE {key} = ?'
    old = db.execute(sql, (values[0],)).fetchone()
    if old is None:
        places = ', '.join(['?'] * len(values))
        db.execute(f'INSERT INTO {table} VALUES ({places})', values)
    elif old != values:
        raise ConflictError(f'Конфликт в {table}, код {values[0]}')
    # Точная копия уже есть в базе. Повторно вставлять её не нужно.


def save_result(db, row):
    start = clean(row['start'])
    attempt = row['no']
    mark = row['value']
    unit = clean(row['unit'])
    judge = clean(row['judge'])
    # Сначала проверяем входные данные. Только корректные строки сравниваем с базой.
    check_attempt(db, start, attempt, mark, unit)
    sql = '''SELECT mark, judge FROM result JOIN journal USING(start_id, attempt)
             WHERE start_id = ? AND attempt = ?'''
    old = db.execute(sql, (start, attempt)).fetchone()
    if old is None:
        insert_attempt(db, start, attempt, mark, judge)
    elif old != (mark, judge):
        raise ConflictError(f'Конфликт результата {start}, попытка {attempt}')


def import_row(db, part, row):
    if not isinstance(row, dict) or None in row:
        raise ValueError('Неверная структура строки')
    if part == 'athletes.csv':
        group = clean(row['group'])
        if group not in ('A', 'B'):
            raise ValueError('Неизвестная категория, допустимы A и B')
        club = clean(row['club'])
        save_item(db, 'team', (club, clean(row['club_name'])))
        save_item(db, 'athlete', (clean(row['bib']), clean(row['full_name']),
                                  group, club))
    elif part == 'events':
        limit = row['maxTries']
        if type(limit) is not int:
            raise ValueError('Лимит должен быть целым')
        save_item(db, 'discipline', (clean(row['id']), clean(row['label']),
                                     clean(row['unit']), limit))
    elif part == 'meets':
        day = clean(row['date'])
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError('Требуется дата ГГГГ-ММ-ДД')
        save_item(db, 'competition', (clean(row['id']), clean(row['title']), day))
    elif part == 'starts':
        save_item(db, 'start', (clean(row['id']), clean(row['meet']),
                                clean(row['bib']), clean(row['event'])))
    elif part == 'results':
        save_result(db, row)


def load(db, folder):
    """Загружаем файлы вместе, ошибочные строки откатываем по одной."""
    parts = read_files(folder)
    errors = []
    with db:
        db.execute('BEGIN IMMEDIATE')
        for part, rows in parts.items():
            first = 2 if part == 'athletes.csv' else 1
            for number, row in enumerate(rows, first):
                db.execute('SAVEPOINT one_row')
                try:
                    import_row(db, part, row)
                except (KeyError, ValueError, OverflowError, sqlite3.IntegrityError) as error:
                    # Ошибка одной записи. Сохраняем остальные строки.
                    db.execute('ROLLBACK TO one_row')
                    source = part if part == 'athletes.csv' else 'protocol.json/' + part
                    item = row if isinstance(row, dict) else {}
                    code = item.get('id') or item.get('start') or item.get('bib')
                    errors.append(dict(source=source, position=number, id=code,
                                       attempt=item.get('no'), reason=str(error)))
                # ConflictError здесь не перехватывается, with db отменит весь импорт.
                db.execute('RELEASE one_row')
    return errors


def write_json(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    path.write_text(text, encoding='utf-8')


def export(db, path):
    """Записываем семь таблиц в JSON, затем сверяем значения и типы."""
    data = {}
    for table in TABLES:
        cursor = db.execute(f'SELECT * FROM {table} ORDER BY 1, 2')
        columns = [field[0] for field in cursor.description]
        data[table] = [dict(zip(columns, row)) for row in cursor]
    write_json(path, data)
    restored = json.loads(path.read_text(encoding='utf-8'))
    if restored != data:
        raise ValueError('Изменились значения в JSON')
    for table in TABLES:
        for i, row in enumerate(data[table]):
            for key, value in row.items():
                if type(restored[table][i][key]) is not type(value):
                    raise ValueError(f'Изменился тип {table}.{key}')
    return len(restored['result'])
