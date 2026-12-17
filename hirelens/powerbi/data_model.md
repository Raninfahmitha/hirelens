# Power BI data model (star schema)

Generate the files: `flask --app run export-powerbi` -> `powerbi/data/*.csv`

```
dim_date ──(Date = AppliedDate)──┐
dim_candidate ─(CandidateKey)────┼── fact_applications ──(ApplicationID)── fact_application_history
dim_job ──────(JobKey)───────────┘
dim_candidate ─(CandidateKey)── bridge_candidate_skill ──(SkillKey)── dim_skill
dim_job ───────(JobKey)──────── bridge_job_skill ───────(SkillKey)── dim_skill
dim_stage  (create in Power BI: Enter Data -> Stage, Order = Applied 1, Under Review 2, Shortlisted 3, Interview Scheduled 4, Selected 5)
```

Relationships: one-to-many from each dimension to the fact (single direction). Mark `dim_date[Date]` as the date table.
Bridge tables resolve the many-to-many between candidates/jobs and skills; set cross-filter direction to *both* on the bridges only.

## Report pages (module 10)
1. **Overview** - KPI cards (Total Applications, Shortlisting Rate, Selection Rate, Avg Time to Hire, Open Vacancies), status donut.
2. **Hiring funnel** - funnel visual on `dim_stage[Stage]` with `[Reached Stage]` and `[Stage Conversion]`.
3. **Candidate demographics** - Gender, Education, City, experience bands.
4. **Job-role analytics** - matrix by `dim_job[JobTitle]`: applications, rates, Avg Suitability.
5. **Source effectiveness** - bar of `[Selection Rate]` by `dim_candidate[Source]`, scatter volume vs rate.
6. **Skills demand** - `[Vacancies Requiring Skill]` vs `[Candidates With Skill]` by `dim_skill[Skill]`.
7. **Monthly hiring trends** - line chart on `dim_date[YearMonth]` with `[Total Applications]`, `[Selected]`, `[Applications MoM %]`.
8. **Time to hire** - histogram (bins of `TimeToHireDays`), `[Avg Time to Hire]`, `[P90 Time to Hire]` by role and source.

Expected values on the demo data (use to validate the model): 500 applications, 47.6% shortlisting, 15.8% selection, 32.2% rejection, 21.5 days average time-to-hire.
