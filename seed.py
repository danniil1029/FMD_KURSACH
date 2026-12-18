"""Создание двух воспроизводимых наборов. Все имена и результаты вымышлены."""
import csv
import json
from pathlib import Path

DATA = Path(__file__).parent / 'data'
TEAMS = ['Вектор', 'Стрела', 'Темп', 'Вымпел']
NAMES = ['Ирина Лукина', 'Анна Зотова', 'Лев Ильин', 'Олег Юдин',
         'Елена Котова', 'Юрий Климов', 'Нина Новикова', 'Роман Ежов',
         'Лидия Орлова', 'Никита Панов', 'Иван Березин', 'Антон Хромов',
         'Дина Лапина', 'Дарья Ким', 'Анна Зотова', 'Максим Яшин',
         'Глеб Рудин', 'Игорь Белов', 'Софья Мирова', 'Владимир Жук',
         'Алексей Лисов', 'Зоя Боброва', 'Мария Титова', 'Семён Белов']
SPORTS = [
    dict(id='LJ', label='Прыжок в длину', unit='м', maxTries=3),
    dict(id='R100', label='Бег на 100 м', unit='с', maxTries=1),
    dict(id='SP', label='Толкание ядра', unit='м', maxTries=3)
]


def write_athletes(folder, count, clubs):
    with (folder / 'athletes.csv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerow(['bib', 'full_name', 'group', 'club', 'club_name'])
        for i in range(count):
            club = i % clubs
            group = 'A' if i % 4 < 2 else 'B'
            writer.writerow([f'A{i+1:02}', NAMES[i], group, f'T{club+1}', TEAMS[club]])
        # Пример ошибки в категории. Команда T9 тоже не должна остаться в базе.
        writer.writerow(['A99', 'Тест ошибки', 'X', 'T9', 'Ошибочная команда'])


def add_start(data, meet, athlete, sport, marks):
    number = len(data['starts']) + 1
    sid = f'S{number:03}'
    data['starts'].append(dict(id=sid, meet=meet, bib=athlete, event=sport['id']))
    for attempt, value in enumerate(marks, 1):
        data['results'].append(dict(start=sid, no=attempt, value=value,
                                    unit=sport['unit'], judge=f'J{1+number%3}'))


def generate(mode):
    folder = DATA / mode
    folder.mkdir(parents=True, exist_ok=True)
    data = dict(events=SPORTS, meets=[], starts=[], results=[])
    total_meets = 1 if mode == 'small' else 4
    for i in range(total_meets):
        data['meets'].append(dict(id=f'M{i+1}', title=f'Кубок кампуса. Этап {i+1}',
                                  date=f'2026-{5+i:02}-16'))

    if mode == 'small':
        write_athletes(folder, 4, 2)
        add_start(data, 'M1', 'A01', SPORTS[0], [5.12, None])
        add_start(data, 'M1', 'A02', SPORTS[0], [5.34])
        add_start(data, 'M1', 'A03', SPORTS[1], [12.4])
        add_start(data, 'M1', 'A04', SPORTS[1], [])
        add_start(data, 'M1', 'A01', SPORTS[1], [None])
    else:
        write_athletes(folder, 24, 4)
        # На каждом этапе выступают 24 человека. Для каждого 17-го старта
        # оставляем протокол пустым. Незачёт обозначаем значением None.
        for stage in range(4):
            for person in range(24):
                i = stage * 24 + person
                sport = SPORTS[(person + stage) % 3]
                base = {'LJ': 4.1, 'R100': 11.5, 'SP': 8.2}[sport['id']]
                marks = []
                if (i + 1) % 17 != 0:
                    for j in range(min(2, sport['maxTries'])):
                        value = round(base + ((i*17 + j*23) % 180) / 100, 2)
                        if (i + j*3) % 11 == 5:
                            value = None
                        marks.append(value)
                add_start(data, f'M{stage+1}', f'A{person+1:02}', sport, marks)

    # Три ошибки для проверки ссылок, единиц и границы номера попытки.
    data['results'].extend([
        dict(start='S999', no=1, value=5.1, unit='м', judge='J1'),
        dict(start='S001', no=3, value=5.1, unit='с', judge='J1'),
        dict(start='S001', no=4, value=5.1, unit='м', judge='J1')
    ])
    text = json.dumps(data, ensure_ascii=False, indent=2)
    (folder / 'protocol.json').write_text(text + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    generate('main')
    generate('small')
    print('Созданы data/main и data/small')
