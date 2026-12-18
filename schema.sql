PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS team (
    team_id TEXT PRIMARY KEY CHECK(length(trim(team_id)) > 0),
    name TEXT NOT NULL UNIQUE CHECK(length(trim(name)) > 0)
) STRICT;

CREATE TABLE IF NOT EXISTS athlete (
    athlete_id TEXT PRIMARY KEY CHECK(length(trim(athlete_id)) > 0),
    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
    category TEXT NOT NULL CHECK(category IN ('A','B')),
    team_id TEXT NOT NULL REFERENCES team
) STRICT;

CREATE TABLE IF NOT EXISTS discipline (
    code TEXT PRIMARY KEY CHECK(length(trim(code)) > 0),
    name TEXT NOT NULL UNIQUE CHECK(length(trim(name)) > 0),
    unit TEXT NOT NULL CHECK(unit IN ('с','м')),
    limit_n INTEGER NOT NULL CHECK(limit_n BETWEEN 1 AND 3)
) STRICT;

CREATE TABLE IF NOT EXISTS competition (
    meet_id TEXT PRIMARY KEY CHECK(length(trim(meet_id)) > 0),
    title TEXT NOT NULL CHECK(length(trim(title)) > 0),
    day TEXT NOT NULL CHECK(day GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
                             AND date(day,'+0 days') IS day)
) STRICT;

CREATE TABLE IF NOT EXISTS start (
    start_id TEXT PRIMARY KEY CHECK(length(trim(start_id)) > 0),
    meet_id TEXT NOT NULL REFERENCES competition,
    athlete_id TEXT NOT NULL REFERENCES athlete,
    code TEXT NOT NULL REFERENCES discipline,
    UNIQUE(meet_id, athlete_id, code)
) STRICT;

-- mark IS NULL означает незачёт. Отсутствие строки означает отсутствие записи.
CREATE TABLE IF NOT EXISTS result (
    start_id TEXT NOT NULL REFERENCES start,
    attempt INTEGER NOT NULL CHECK(attempt BETWEEN 1 AND 3),
    mark REAL CHECK(mark IS NULL OR mark > 0),
    PRIMARY KEY(start_id, attempt)
) STRICT;

CREATE TABLE IF NOT EXISTS journal (
    start_id TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    judge TEXT NOT NULL CHECK(length(trim(judge)) > 0),
    PRIMARY KEY(start_id, attempt),
    FOREIGN KEY(start_id, attempt) REFERENCES result(start_id, attempt)
) STRICT;

CREATE INDEX IF NOT EXISTS ix_day ON competition(day, meet_id);
