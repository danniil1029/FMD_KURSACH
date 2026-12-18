"""Три отчёта и сверка фактов с основной базой."""
from database import ROOT

REPORTS = {
    'by_day': '''SELECT d.day, COUNT(f.start_id) FROM mart.dim_day d
                 LEFT JOIN mart.fact_attempt f USING(day) GROUP BY d.day ORDER BY d.day''',
    'by_sport': '''SELECT d.code, d.name, COALESCE(SUM(f.valid),0)
                   FROM mart.dim_sport d LEFT JOIN mart.fact_attempt f USING(code)
                   GROUP BY d.code, d.name ORDER BY d.code''',
    'by_group': '''SELECT g.category, COALESCE(SUM(total),0), COALESCE(SUM(valid),0),
                          ROUND(100.0*SUM(valid)/NULLIF(SUM(total),0),2)
                   FROM mart.dim_group g LEFT JOIN mart.fact_attempt f USING(category)
                   GROUP BY g.category ORDER BY g.category'''
}


def analytics(db, filename=':memory:'):
    db.execute('ATTACH DATABASE ? AS mart', (str(filename),))
    # Одна строка факта соответствует одной попытке протокола.
    try:
        db.executescript((ROOT / 'analytics.sql').read_text(encoding='utf-8'))
        source = db.execute('SELECT COUNT(*), COUNT(attempt), COUNT(mark) FROM result').fetchone()
        totals = 'SELECT COUNT(*), COALESCE(SUM(total),0), COALESCE(SUM(valid),0) FROM mart.fact_attempt'
        facts = db.execute(totals).fetchone()
        joined = db.execute(totals + ''' JOIN mart.dim_day USING(day)
            JOIN mart.dim_sport USING(code) JOIN mart.dim_group USING(category)''').fetchone()
        if source != facts or facts != joined:
            raise ValueError('Ошибка сверки числа фактов и сумм')
        report = {}
        for name, sql in REPORTS.items():
            report[name] = db.execute(sql).fetchall()
        db.commit()
        return dict(source=source, facts=facts, joined=joined, **report)
    except Exception:
        db.rollback()
        raise
    finally:
        db.execute('DETACH DATABASE mart')
