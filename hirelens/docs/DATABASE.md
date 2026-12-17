# Database design

Ten normalised tables. `sql/schema_mysql.sql` is generated from `app/models.py`, so code and DDL cannot drift.

```mermaid
erDiagram
    users ||--o{ candidates : creates
    users ||--o{ jobs : creates
    users ||--o{ application_history : changes
    users ||--o{ interviews : conducts
    candidates ||--o{ applications : submits
    jobs ||--o{ applications : receives
    applications ||--o{ application_history : logs
    applications ||--o{ interviews : has
    candidates ||--o| resume_details : "parsed into"
    candidates ||--o{ candidate_skills : has
    jobs ||--o{ job_skills : requires
    skills ||--o{ candidate_skills : ""
    skills ||--o{ job_skills : ""
```

| Table | Purpose | Notes |
|---|---|---|
| users | Admin / recruiter accounts | PBKDF2-SHA256 password hash, role, active flag |
| candidates | Candidate profile | unique email; source, education, experience, resume score |
| jobs | Vacancies | Open/Closed, openings, minimum experience |
| applications | Candidate-job link | unique (candidate, job); status, match + suitability scores |
| skills | Skill catalogue | canonical names + category |
| candidate_skills | Candidate-skill mapping | composite PK |
| job_skills | Required/preferred skills | `is_mandatory` flag (mandatory counts double in matching) |
| interviews | Schedule + outcome | round, mode, result, rating, feedback |
| resume_details | Parser output | raw text, parsed name/email/phone, education JSON, skills JSON |
| application_history | Status audit trail | from/to status, who, when, note. Feeds the funnel and time-to-hire |

**Why a history table:** the funnel counts applications that *ever reached* a stage. A single `status` column cannot answer that
(a rejected candidate who was shortlisted would vanish from the shortlist count).

**MongoDB** holds the unstructured side: full resume text + parsed JSON (`resume_documents`) and the security audit trail
(`audit_events`). Without a Mongo server the same interface writes JSON-lines files, so the project runs anywhere.

## Workflow rules (enforced in `services.change_status`)
`Applied -> Under Review -> Shortlisted -> Interview Scheduled -> Selected`, with `Rejected` reachable from every non-final stage
and `Rejected -> Under Review` for re-opening. Skipping stages is refused; moving to *Interview Scheduled* requires a date.

## Matching formula (`app/matching.py`)
`skill_match = matched weight / total weight` (mandatory = 2, preferred = 1)
`suitability = 0.65 x skill_match + 0.20 x experience_fit + 0.15 x resume_score`
Verdict: **Recommended** (suitability >= 70 and no mandatory skill missing), **Review** (>= 50), otherwise **Weak fit**.
