-- Recruitment KPI queries (MySQL 8).  Run against the schema in sql/schema_mysql.sql.

-- 1. Headline KPIs
SELECT COUNT(*)                                                         AS total_applications,
       ROUND(100 * AVG(reached.shortlisted), 1)                         AS shortlisting_rate_pct,
       ROUND(100 * AVG(a.status = 'Selected'), 1)                       AS selection_rate_pct,
       ROUND(100 * AVG(a.status = 'Rejected'), 1)                       AS rejection_rate_pct,
       ROUND(AVG(CASE WHEN a.status = 'Selected' THEN DATEDIFF(a.decided_at, a.applied_at) END), 1) AS avg_time_to_hire_days
FROM applications a
JOIN (SELECT application_id, MAX(to_status IN ('Shortlisted','Interview Scheduled','Selected')) AS shortlisted
      FROM application_history GROUP BY application_id) reached ON reached.application_id = a.id;

-- 2. Applications per vacancy
SELECT j.code, j.title, j.status, COUNT(a.id) AS applications, j.openings,
       SUM(a.status = 'Selected') AS selected
FROM jobs j LEFT JOIN applications a ON a.job_id = j.id GROUP BY j.id ORDER BY applications DESC;

-- 3. Hiring funnel (applications that ever reached each stage)
SELECT to_status AS stage, COUNT(DISTINCT application_id) AS applications
FROM application_history
WHERE to_status <> 'Rejected'
GROUP BY to_status
ORDER BY FIELD(to_status, 'Applied','Under Review','Shortlisted','Interview Scheduled','Selected');

-- 4. Interview-to-selection conversion
SELECT ROUND(100 * SUM(a.status = 'Selected') / COUNT(*), 1) AS interview_to_selection_pct
FROM applications a
WHERE EXISTS (SELECT 1 FROM application_history h WHERE h.application_id = a.id AND h.to_status = 'Interview Scheduled');

-- 5. Recruitment source effectiveness (window function ranks sources by selection rate)
SELECT source, applications, selected, selection_rate_pct,
       RANK() OVER (ORDER BY selection_rate_pct DESC) AS rank_by_selection
FROM (SELECT c.source, COUNT(*) AS applications, SUM(a.status = 'Selected') AS selected,
             ROUND(100 * AVG(a.status = 'Selected'), 1) AS selection_rate_pct
      FROM applications a JOIN candidates c ON c.id = a.candidate_id GROUP BY c.source) s;

-- 6. Monthly applications, hires and month-over-month change
SELECT month, applications,
       applications - LAG(applications) OVER (ORDER BY month) AS change_vs_prev_month
FROM (SELECT DATE_FORMAT(applied_at, '%Y-%m') AS month, COUNT(*) AS applications FROM applications GROUP BY 1) m;

-- 7. Time-to-hire by role
SELECT j.title, COUNT(*) AS hires, ROUND(AVG(DATEDIFF(a.decided_at, a.applied_at)), 1) AS avg_days,
       MIN(DATEDIFF(a.decided_at, a.applied_at)) AS fastest, MAX(DATEDIFF(a.decided_at, a.applied_at)) AS slowest
FROM applications a JOIN jobs j ON j.id = a.job_id WHERE a.status = 'Selected' GROUP BY j.title ORDER BY avg_days;

-- 8. Skills demand vs supply
SELECT s.name AS skill, COALESCE(d.vacancies, 0) AS vacancies_requiring, COALESCE(c.candidates, 0) AS candidates_with_skill
FROM skills s
LEFT JOIN (SELECT skill_id, COUNT(*) AS vacancies FROM job_skills GROUP BY skill_id) d ON d.skill_id = s.id
LEFT JOIN (SELECT skill_id, COUNT(*) AS candidates FROM candidate_skills GROUP BY skill_id) c ON c.skill_id = s.id
ORDER BY vacancies_requiring DESC, candidates_with_skill DESC;

-- 9. Where do rejected candidates drop out?
SELECT prev.to_status AS last_stage_before_rejection, COUNT(*) AS rejections
FROM application_history r
JOIN application_history prev ON prev.application_id = r.application_id AND prev.to_status = r.from_status
WHERE r.to_status = 'Rejected' GROUP BY prev.to_status;

-- 10. Top 5 suitable pending candidates per open vacancy
SELECT * FROM (
  SELECT j.code, c.name, a.suitability, ROW_NUMBER() OVER (PARTITION BY j.id ORDER BY a.suitability DESC) AS rn
  FROM applications a JOIN jobs j ON j.id = a.job_id JOIN candidates c ON c.id = a.candidate_id
  WHERE j.status = 'Open' AND a.status IN ('Applied','Under Review')) t WHERE rn <= 5;
