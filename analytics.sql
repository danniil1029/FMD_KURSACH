-- Перестраиваемая аналитическая база подключена под именем mart.
BEGIN;
DROP TABLE IF EXISTS mart.fact_attempt;
DROP TABLE IF EXISTS mart.dim_day;
DROP TABLE IF EXISTS mart.dim_sport;
DROP TABLE IF EXISTS mart.dim_group;
CREATE TABLE mart.dim_day(day TEXT PRIMARY KEY, month TEXT NOT NULL) STRICT;
CREATE TABLE mart.dim_sport(code TEXT PRIMARY KEY, name TEXT NOT NULL) STRICT;
CREATE TABLE mart.dim_group(category TEXT PRIMARY KEY) STRICT;
CREATE TABLE mart.fact_attempt(
    start_id TEXT NOT NULL, attempt INTEGER NOT NULL,
    day TEXT NOT NULL REFERENCES dim_day,
    code TEXT NOT NULL REFERENCES dim_sport,
    category TEXT NOT NULL REFERENCES dim_group,
    total INTEGER NOT NULL CHECK(total=1),
    valid INTEGER NOT NULL CHECK(valid IN (0,1)),
    PRIMARY KEY(start_id, attempt)
) STRICT;

INSERT INTO mart.dim_day SELECT DISTINCT day, substr(day,1,7) FROM main.competition;
INSERT INTO mart.dim_sport SELECT code, name FROM main.discipline;
INSERT INTO mart.dim_group VALUES ('A'), ('B');
INSERT INTO mart.fact_attempt
SELECT r.start_id, r.attempt, c.day, s.code, a.category, 1, r.mark IS NOT NULL
FROM main.result r JOIN main.start s USING(start_id)
JOIN main.competition c USING(meet_id) JOIN main.athlete a USING(athlete_id);
