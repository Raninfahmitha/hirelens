"""Module 8 - Exploratory data analysis (Pandas, NumPy, Matplotlib).

    python analytics/clean_data.py && python analytics/eda.py
Writes charts to analytics/output/ and a findings summary to analytics/output/eda_summary.md
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "analytics", "output")
os.makedirs(OUT, exist_ok=True)
df = pd.read_csv(os.path.join(ROOT, "data/processed/candidates_clean.csv"), parse_dates=["ApplicationDate"])

TEAL, NAVY, GREEN, GREY = "#0f6b7a", "#14293d", "#23784a", "#9aa7b4"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 10, "axes.titleweight": "600"})
notes = []


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name + ".png"), dpi=150)
    plt.close(fig)


# 1 experience distribution (+ IQR outlier fence)
fig, ax = plt.subplots(figsize=(7, 4))
ax.hist(df.ExperienceYears, bins=np.arange(0, 9.5, 1), color=TEAL, edgecolor="white")
ax.set(title="Candidate experience distribution", xlabel="Years of experience", ylabel="Candidates")
save(fig, "01_experience_distribution")
notes.append(f"Experience: mean {df.ExperienceYears.mean():.1f} yrs, median {df.ExperienceYears.median():.1f}; "
             f"{(df.ExperienceYears <= 1).mean():.0%} of applicants have at most 1 year.")

# 2 most demanded skills
skills = df.assign(Skill=df.Skills.str.split(", ")).explode("Skill").Skill.value_counts()
fig, ax = plt.subplots(figsize=(7, 4.5))
skills.sort_values().plot.barh(ax=ax, color=TEAL)
ax.set(title="Most common candidate skills", xlabel="Candidates")
save(fig, "02_skills")
notes.append(f"Skills: top three are {', '.join(skills.index[:3])} ({skills.iloc[0]} to {skills.iloc[2]} candidates).")

# 3 applications by job role
role = df.JobRole.value_counts()
fig, ax = plt.subplots(figsize=(7, 4))
role.plot.bar(ax=ax, color=NAVY, rot=25)
ax.set(title="Applications by job role", ylabel="Applications", xlabel="")
save(fig, "03_applications_by_role")
notes.append(f"Roles: {role.index[0]} receives the most applications ({role.iloc[0]}); {role.index[-1]} the fewest ({role.iloc[-1]}).")

# 4 education
edu = df.Education.value_counts()
fig, ax = plt.subplots(figsize=(7, 4))
edu.plot.bar(ax=ax, color=TEAL, rot=0)
ax.set(title="Candidate education levels", ylabel="Candidates", xlabel="")
save(fig, "04_education")

# 5 location
city = df.City.value_counts().sort_values()
fig, ax = plt.subplots(figsize=(7, 4))
city.plot.barh(ax=ax, color=NAVY)
ax.set(title="Applications by location", xlabel="Applications")
save(fig, "05_location")

# 6 trend over time
m = df.groupby(df.ApplicationDate.dt.to_period("M")).size()
sel = df[df.Status == "Selected"].groupby(df.ApplicationDate.dt.to_period("M")).size().reindex(m.index, fill_value=0)
fig, ax = plt.subplots(figsize=(8, 4))
ax.bar(m.index.astype(str), m.values, color="#b9d9de", label="Applications")
ax.plot(m.index.astype(str), sel.values, color=GREEN, marker="o", label="Selected (by application month)")
ax.set(title="Recruitment trend over time", ylabel="Count"); ax.legend(frameon=False); plt.setp(ax.get_xticklabels(), rotation=45)
save(fig, "06_monthly_trend")
notes.append(f"Trend: busiest month {m.idxmax()} ({m.max()} applications), quietest {m.idxmin()} ({m.min()}).")

# 7 status distribution
st = df.Status.value_counts().reindex(["Applied", "Under Review", "Shortlisted", "Interview Scheduled", "Selected", "Rejected"])
fig, ax = plt.subplots(figsize=(7, 4))
ax.bar(st.index, st.values, color=[GREY, "#c9a24a", "#2b62c2", "#6544b8", GREEN, "#b23a32"])
ax.set(title="Application status distribution", ylabel="Applications"); plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
save(fig, "07_status_distribution")

# extras: resume-score by outcome + correlation check
fig, ax = plt.subplots(figsize=(7, 4))
df.boxplot(column="ResumeScore", by="Status", ax=ax, grid=False)
ax.set(title="Resume score by status", xlabel="", ylabel="Resume score"); fig.suptitle(""); plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
save(fig, "08_resume_score_by_status")
corr = df.assign(sel=(df.Status == "Selected").astype(int))[["ExperienceYears", "ResumeScore", "sel"]].corr().loc["sel"]
notes.append(f"Does experience or resume score predict selection?  Correlation with 'selected': experience {corr['ExperienceYears']:+.2f}, "
             f"resume score {corr['ResumeScore']:+.2f}. Values near 0 mean weak signal in this dataset.")

with open(os.path.join(OUT, "eda_summary.md"), "w") as fh:
    fh.write("# EDA findings\n\n" + "\n".join(f"- {n}" for n in notes) + "\n")
print("\n".join(notes))
