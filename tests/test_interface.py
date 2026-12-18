"""Проверки меню и терминала на временных базах, без изменения рабочих данных."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import main
from interface import check_query


class InterfaceTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name)
        replacement = patch.object(main, 'OUT', self.out)
        replacement.start()
        self.addCleanup(replacement.stop)

    def simulate(self, args, answers=()):
        output = io.StringIO()
        with patch('sys.argv', ['main.py'] + args), patch('builtins.input', side_effect=answers):
            with redirect_stdout(output):
                main.main()
        return output.getvalue()

    def read(self, name):
        return json.loads((self.out / name).read_text(encoding='utf-8'))

    def test_menu_query(self):
        text = self.simulate([], ['7', '1', '3', '', '', '', '', '3', '4', '0'])
        self.assertIn('Всего строк: 437. Отклонено: 4.', text)
        self.assertIn('Всего строк: 25. Отклонено: 4.', text)
        self.assertEqual(self.read('small_q3.json')[0][1], 'Анна Зотова')
        self.assertEqual(self.read('small_analytics.json')['facts'], [5, 5, 3])
        self.assertEqual(len(self.read('small_export.json')['result']), 5)

    def test_manual_entry(self):
        attempt = ['2', 's004', '1', '12,85', 'с', 'j4']
        text = self.simulate(['--small'], attempt + attempt + ['8', '1', '9', '0'])
        self.assertIn('уже занят', text)
        self.assertIn('Всего строк: 27.', text)
        self.assertEqual(self.read('small_q9.json'), [])

    def test_period(self):
        for day in ['2026-02-29', '2026-04-30', '01.05.2026']:
            with self.subTest(day=day), self.assertRaises(ValueError):
                check_query(dict(number=1, since='2026-05-01', until=day))

    def test_cli_foul(self):
        self.simulate(['--small', 'load'])
        self.simulate(['--small', 'add', 'S004', '1', 'null', 'с', 'J4'])
        self.simulate(['--small', 'query', '7'])
        self.assertIn(['S004', 1, 0], self.read('small_q7.json'))
