-- 1. Отбор соревнований за период, включая обе границы
SELECT meet_id, day FROM competition
WHERE day BETWEEN :since AND :until ORDER BY day, meet_id;

-- 2. Отбор участников категории
SELECT athlete_id, name FROM athlete WHERE category = :category ORDER BY athlete_id;

-- 3. Протокол зачтённых попыток в одной группе сравнения
SELECT a.athlete_id, a.name, r.mark, d.unit
FROM start s JOIN athlete a USING(athlete_id)
JOIN discipline d USING(code) JOIN result r USING(start_id)
WHERE s.meet_id = :meet AND s.code = :code AND a.category = :category
  AND r.attempt = :attempt AND r.mark IS NOT NULL
ORDER BY CASE WHEN d.unit = 'с' THEN r.mark ELSE -r.mark END, a.athlete_id;

-- 4. Состав команды
SELECT t.name AS team, a.athlete_id, a.name, a.category
FROM team t JOIN athlete a USING(team_id)
WHERE t.team_id = :team ORDER BY a.athlete_id;

-- 5. Все старты соревнования, включая старты без выбранной попытки
SELECT s.start_id, r.attempt, r.mark FROM start s
LEFT JOIN result r ON s.start_id = r.start_id AND r.attempt = :attempt
WHERE s.meet_id = :meet ORDER BY s.start_id;

-- 6. Сколько стартов в каждой дисциплине
SELECT code, COUNT(*) AS starts FROM start GROUP BY code ORDER BY code;

-- 7. Число записанных и зачтённых попыток каждого старта
SELECT s.start_id, COUNT(r.attempt) AS attempts, COUNT(r.mark) AS valid
FROM start s LEFT JOIN result r USING(start_id)
GROUP BY s.start_id ORDER BY s.start_id;

-- 8. Сколько участников в каждой команде
SELECT t.team_id, COUNT(a.athlete_id) AS athletes
FROM team t LEFT JOIN athlete a USING(team_id)
GROUP BY t.team_id ORDER BY t.team_id;

-- 9. Старты без единой записи о попытке
SELECT s.start_id FROM start s WHERE NOT EXISTS
(SELECT 1 FROM result r WHERE r.start_id = s.start_id) ORDER BY s.start_id;

-- 10. Участники, имеющие хотя бы один зачтённый результат
SELECT a.athlete_id FROM athlete a WHERE EXISTS
(SELECT 1 FROM start s JOIN result r USING(start_id)
 WHERE s.athlete_id = a.athlete_id AND r.mark IS NOT NULL) ORDER BY a.athlete_id;

-- 11. Внести результат
INSERT INTO result(start_id, attempt, mark) VALUES (:start, :attempt, :mark);

-- 12. Указать судью, внёсшего результат
INSERT INTO journal(start_id, attempt, judge) VALUES (:start, :attempt, :judge);
