"""Точка входа. Программа принимает команды из меню или из терминала."""
import csv
import sqlite3
from contextlib import closing

from analytics import analytics
from benchmark import benchmark
from database import ROOT, QUERIES, connect, register, snapshot
from import_data import ConflictError, export, load, write_json
from interface import check_query, menu, options

OUT = ROOT / 'results'
ERRORS = (ValueError, ConflictError, sqlite3.Error, csv.Error, OSError)
NAMES = {'team': 'Команды', 'athlete': 'Спортсмены', 'discipline': 'Дисциплины',
         'competition': 'Соревнования', 'start': 'Старты', 'result': 'Попытки',
         'journal': 'Записи судей'}


def load_data(db, mode):
    errors = load(db, ROOT / 'data' / mode)
    path = OUT / f'{mode}_errors.json'
    write_json(path, errors)
    total = 0
    for table, rows in snapshot(db).items():
        print(f'{NAMES[table]}: {len(rows)}')
        total += len(rows)
    print(f'Всего строк: {total}. Отклонено: {len(errors)}.')
    if errors:
        print('В учебных файлах предусмотрены четыре ошибки для проверки.')
        for item in errors:
            print(f"  {item['id']} — {item['reason']}")
        print('Подробности:', path)


def show_query(db, mode, params):
    check_query(params)
    number = params['number']
    cursor = db.execute(QUERIES[number], params)
    rows = cursor.fetchall()
    print(' | '.join(field[0] for field in cursor.description))
    for row in rows:
        print(' | '.join('NULL' if x is None else str(x) for x in row))
    print('Строк:', len(rows))
    write_json(OUT / f'{mode}_q{number}.json', rows)


def add_attempt(db, params):
    text = params['mark'].strip().lower()
    mark = None if text == 'null' else float(text.replace(',', '.'))
    try:
        register(db, params['start'], params['attempt'], mark, params['unit'], params['judge'])
    except sqlite3.IntegrityError as error:
        if 'UNIQUE constraint failed: result.' in str(error):
            raise ValueError('Этот номер попытки для старта уже занят') from error
        raise
    print('Результат и запись журнала сохранены.')


def show_analytics(db, mode):
    report = analytics(db, OUT / f'{mode}_mart.sqlite')
    write_json(OUT / f'{mode}_analytics.json', report)
    print('Попытки по датам')
    for day, count in report['by_day']:
        print(day, '—', count)
    print('Зачёты по дисциплинам')
    for code, name, valid in report['by_sport']:
        print(code, name, '—', valid)
    print('Доля зачётов по категориям')
    for group, total, valid, percent in report['by_group']:
        share = 'нет попыток' if percent is None else f'{percent:.2f} %'
        print(f'{group} — {valid} из {total} ({share})')
    print('Сверка пройдена. Попыток:', report['facts'][1], 'Зачётов:', report['facts'][2])


def show_rollback():
    # Опыт проводится в памяти и не меняет рабочие данные.
    with closing(connect()) as db:
        load(db, ROOT / 'data/small')
        before = snapshot(db)
        try:
            register(db, 'S004', 1, 12.85, 'с', 'J4', fail=True)
        except RuntimeError as error:
            print(error)
        if db.in_transaction or snapshot(db) != before:
            raise ValueError('Ошибка отката')
        print('Транзакция завершена. Все семь таблиц совпали.')


def run(mode, action, params):
    """Выбираем одну операцию. Два эксперимента работают отдельно в памяти."""
    if action == 'rollback':
        show_rollback()
        return
    if action == 'index':
        info = benchmark()
        write_json(OUT / 'index.json', info)
        print('Совпало строк:', info['count'])
        print('Без индекса, мс:', info['before']['median_ms'])
        print('С индексом, мс:', info['after']['median_ms'])
        return

    path = OUT / f'{mode}.sqlite'
    if action != 'load' and not path.exists():
        raise ValueError('Сначала выполните load для выбранного набора')
    with closing(connect(path)) as db:
        if action == 'load':
            load_data(db, mode)
        elif action == 'query':
            show_query(db, mode, params)
        elif action == 'add':
            add_attempt(db, params)
        elif action == 'analytics':
            show_analytics(db, mode)
        elif action == 'export':
            path = OUT / f'{mode}_export.json'
            count = export(db, path)
            print('Обратное чтение успешно. Попыток:', count)
            print('Файл:', path)


def main():
    args = options()
    mode = 'small' if args.small else 'main'
    OUT.mkdir(exist_ok=True)
    if args.action:
        run(mode, args.action, vars(args))
        return

    run(mode, 'load', {})
    while True:
        try:
            action, params = menu(mode)
            if action == 'exit':
                return
            if action == 'switch':
                other = 'main' if mode == 'small' else 'small'
                run(other, 'load', {})
                mode = other
            else:
                run(mode, action, params)
        except ERRORS as error:
            print('Ошибка:', error)


if __name__ == '__main__':
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print('Работа завершена.')
    except ERRORS as error:
        raise SystemExit(f'Ошибка: {error}')
