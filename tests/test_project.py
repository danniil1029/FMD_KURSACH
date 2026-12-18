import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from database import ROOT, QUERIES, connect, register, snapshot
from import_data import ConflictError, load, export, import_row
from analytics import analytics
from benchmark import benchmark


class ProtocolTest(unittest.TestCase):
    def setUp(self):
        self.db = connect()
        self.addCleanup(self.db.close)
        self.directory = ROOT / 'data/small'
        self.errors = load(self.db, self.directory)

    def query(self, n, **params):
        return self.db.execute(QUERIES[n], params).fetchall()

    def test_duplicate_key(self):
        with self.assertRaises(sqlite3.IntegrityError):
            register(self.db, 'S001', 1, 5.12, 'м', 'J2')

    def test_same_start(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO start VALUES ('S999','M1','A01','LJ')")

    def test_foreign_key(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO start VALUES ('S999','M1','A99','LJ')")

    def test_bad_values(self):
        for value in [0, -1, True, float('inf'), float('nan')]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                register(self.db, 'S004', 1, value, 'с', 'J4')
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO result VALUES ('S004',1,-1)")

    def test_unit_and_limit(self):
        for attempt, unit in [(2,'с'), (1,'м'), (0,'с'), (1.5,'с')]:
            with self.assertRaises(ValueError):
                register(self.db, 'S004', attempt, 12.85, unit, 'J4')

    def test_empty(self):
        self.assertEqual(self.query(1, since='2025-01-01', until='2025-12-31'), [])

    def test_ranking(self):
        self.assertEqual(self.query(3, meet='M1', code='LJ', category='A', attempt=1),
                         [('A02','Анна Зотова',5.34,'м'), ('A01','Ирина Лукина',5.12,'м')])
        self.assertEqual(self.query(3, meet='M1', code='LJ', category='A', attempt=2), [])

    def test_missing_and_foul(self):
        self.assertEqual(self.query(5, meet='M1', attempt=1),
                         [('S001',1,5.12), ('S002',1,5.34), ('S003',1,12.4),
                          ('S004',None,None), ('S005',1,None)])
        self.assertEqual(self.query(9), [('S004',)])

    def test_other_queries(self):
        self.assertEqual(self.query(1, since='2026-05-16', until='2026-05-16'),
                         [('M1','2026-05-16')])
        self.assertEqual(len(self.query(2, category='A')), 2)
        self.assertEqual(len(self.query(4, team='T1')), 2)
        self.assertEqual(self.query(6), [('LJ',2), ('R100',3)])
        self.assertEqual(self.query(7), [('S001',2,1), ('S002',1,1), ('S003',1,1),
                                         ('S004',0,0), ('S005',1,0)])
        self.assertEqual(self.query(8), [('T1',2), ('T2',2)])
        self.assertEqual(self.query(10), [('A01',), ('A02',), ('A03',)])

    def test_rollback(self):
        before = snapshot(self.db)
        with self.assertRaisesRegex(RuntimeError, 'Контрольный сбой'):
            register(self.db, 'S004', 1, 12.85, 'с', 'J4', fail=True)
        self.assertEqual(before, snapshot(self.db))
        self.assertFalse(self.db.in_transaction)

    def test_success(self):
        register(self.db, 'S004', 1, 12.85, 'с', 'J4')
        self.assertEqual(self.query(9), [])
        self.assertIn(('S004',1,'J4'), snapshot(self.db)['journal'])
        self.assertEqual([r[2] for r in self.query(3, meet='M1', code='R100',
                                                   category='B', attempt=1)], [12.4,12.85])

    def test_import_again(self):
        before = snapshot(self.db)
        self.assertEqual(self.errors, load(self.db, self.directory))
        self.assertEqual(before, snapshot(self.db))
        self.assertEqual([e['id'] for e in self.errors], ['A99','S999','S001','S001'])
        self.assertNotIn(('T9','Ошибочная команда'), before['team'])

    def test_reload_after_jump(self):
        # В файле заведомо ошибочная попытка S001 № 3 в секундах.
        register(self.db, 'S001', 3, 5.62, 'м', 'J4')
        before = snapshot(self.db)
        self.assertEqual(self.errors, load(self.db, self.directory))
        self.assertEqual(snapshot(self.db), before)

    def test_conflict(self):
        before = snapshot(self.db)
        with self.assertRaisesRegex(ConflictError, 'Конфликт'):
            import_row(self.db, 'results', dict(start='S001', no=1, value=6, unit='м', judge='J2'))
        self.assertEqual(before, snapshot(self.db))

    def test_file_conflict(self):
        # Уникальный старт должен откатиться вместе с конфликтующим результатом.
        before = snapshot(self.db)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            csv = (self.directory / 'athletes.csv').read_bytes()
            (folder / 'athletes.csv').write_bytes(csv)
            data = json.loads((self.directory / 'protocol.json').read_text(encoding='utf-8'))
            data['starts'].append(dict(id='S006', meet='M1', bib='A03', event='LJ'))
            data['results'].append(dict(start='S001', no=1, value=6, unit='м', judge='J2'))
            (folder / 'protocol.json').write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ConflictError):
                load(self.db, folder)
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(snapshot(self.db), before)

    def test_invalid_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'athletes.csv').write_text('bib,group', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'заголовок'):
                load(self.db, folder)

    def test_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'out.json'
            self.assertEqual(export(self.db, path), 5)
            data = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(data['result'][1], dict(start_id='S001', attempt=2, mark=None))
            self.assertEqual({(r['start_id'],r['attempt']) for r in data['result']},
                             {(r['start_id'],r['attempt']) for r in data['journal']})

    def test_star(self):
        report = analytics(self.db)
        self.assertEqual(report['joined'], (5,5,3))
        self.assertEqual(report['by_group'], [('A',4,2,50.0), ('B',1,1,100.0)])
        self.assertEqual(report['by_day'], [('2026-05-16',5)])
        self.assertEqual([row[2] for row in report['by_sport']], [2,1,0])

    def test_empty_group(self):
        with self.db:
            self.db.execute('DELETE FROM journal')
            self.db.execute('DELETE FROM result')
        self.assertEqual(analytics(self.db)['by_group'], [('A',0,0,None), ('B',0,0,None)])

    def test_index(self):
        info = benchmark()
        self.assertTrue(info['equal'])
        self.assertEqual(info['count'], 140)
        for key in ['before','after']:
            self.assertEqual(len(info[key]['ms']), 7)

    def test_main(self):
        db = connect()
        self.addCleanup(db.close)
        self.assertEqual(len(load(db, ROOT / 'data/main')), 4)
        before = snapshot(db)
        self.assertTrue(200 <= sum(map(len, before.values())) <= 500)
        load(db, ROOT / 'data/main')
        self.assertEqual(before, snapshot(db))
        self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
        self.assertEqual(analytics(db)['facts'][0], len(before['result']))
