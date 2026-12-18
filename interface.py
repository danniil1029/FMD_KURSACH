"""Два способа ввести одну и ту же команду — меню и аргументы терминала."""
import argparse
from datetime import date

MENU = {
    '0': 'exit', '1': 'query', '2': 'add', '3': 'analytics', '4': 'export',
    '5': 'rollback', '6': 'index', '7': 'switch', '8': 'load',
}
QUESTIONS = [
    'Соревнования за период', 'Спортсмены категории', 'Протокол попытки',
    'Состав команды', 'Старты с выбранной попыткой и без неё',
    'Число стартов по дисциплинам', 'Попытки и зачёты по стартам',
    'Размеры команд', 'Старты без результатов', 'Спортсмены с зачётом',
]


def ask(label, default=''):
    hint = f' [{default}]' if default else ''
    return input(label + hint + ': ').strip() or default


def ask_query():
    for number, name in enumerate(QUESTIONS, 1):
        print(f'{number:2}. {name}')
    number = int(ask('Номер запроса', '3'))
    if not 1 <= number <= 10:
        raise ValueError('Укажите номер от 1 до 10')
    params = {'number': number}
    if number == 1:
        params['since'] = ask('Начало периода', '2026-05-01')
        params['until'] = ask('Конец периода', '2026-05-31')
    if number in (3, 5):
        params['meet'] = ask('Соревнование', 'M1').upper()
        params['attempt'] = int(ask('Попытка', '1'))
    if number == 3:
        params['code'] = ask('Дисциплина (LJ, R100, SP)', 'LJ').upper()
    if number in (2, 3):
        params['category'] = ask('Категория (A, B)', 'A').upper()
    if number == 4:
        params['team'] = ask('Команда', 'T1').upper()
    return params


def menu(mode):
    label = 'малый' if mode == 'small' else 'основной'
    print(f'\nУчёт соревнований и результатов. Набор — {label}')
    print('1. Выполнить запрос        2. Внести попытку')
    print('3. Показать аналитику      4. Выгрузить JSON')
    print('5. Проверить откат         6. Сравнить планы и время')
    print('7. Сменить набор           8. Повторить загрузку')
    print('0. Выйти')
    action = MENU.get(ask('Ваш выбор'))
    if action is None:
        raise ValueError('Выберите пункт от 0 до 8')
    if action == 'query':
        return action, ask_query()
    if action == 'add':
        return action, dict(start=ask('Код старта').upper(),
                            attempt=int(ask('Номер попытки', '1')),
                            mark=ask('Результат или null при незачёте'),
                            unit=ask('Единица (м или с кириллицей)'),
                            judge=ask('Код судьи').upper())
    return action, {}


def check_query(params):
    """Отсекаем некорректный диапазон до обращения к базе."""
    if params['number'] == 1:
        for key in ('since', 'until'):
            day = params[key]
            if date.fromisoformat(day).isoformat() != day:
                raise ValueError('Для даты нужен формат ГГГГ-ММ-ДД')
        if params['since'] > params['until']:
            raise ValueError('Начало периода позже его окончания')
    if params.get('category', 'A') not in ('A', 'B'):
        raise ValueError('Введите A или B латиницей')
    if params.get('attempt', 1) not in (1, 2, 3):
        raise ValueError('Номер попытки должен быть от 1 до 3')


def options():
    parser = argparse.ArgumentParser(description='Учёт соревнований и результатов')
    parser.add_argument('--small', action='store_true', help='малый набор')
    commands = parser.add_subparsers(dest='action')
    commands.add_parser('load', help='загрузить CSV и JSON')
    commands.add_parser('index', help='сравнить время запроса с индексом и без него')
    commands.add_parser('analytics', help='построить три отчёта')
    commands.add_parser('export', help='сохранить таблицы в JSON')
    commands.add_parser('rollback', help='показать откат при сбое')

    query = commands.add_parser('query', help='выборка по номеру')
    query.add_argument('number', type=int, choices=range(1, 11))
    query.add_argument('--since', default='2026-05-01')
    query.add_argument('--until', default='2026-05-31')
    query.add_argument('--category', choices=['A', 'B'], default='A')
    query.add_argument('--meet', default='M1')
    query.add_argument('--code', default='LJ')
    query.add_argument('--team', default='T1')
    query.add_argument('--attempt', type=int, choices=[1, 2, 3], default=1)

    add = commands.add_parser('add', help='зарегистрировать попытку')
    add.add_argument('start')
    add.add_argument('attempt', type=int)
    add.add_argument('mark', help='число или null при незачёте')
    add.add_argument('unit', help='с или м кириллицей')
    add.add_argument('judge')
    return parser.parse_args()
