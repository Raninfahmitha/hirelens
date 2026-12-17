"""Module 7 - data cleaning & preprocessing (Pandas / NumPy).

`clean_candidates(df)` takes a raw recruitment export and returns (analysis_ready_df, report).
Every step records what it changed so the result can be audited.
"""
import difflib
import re

import numpy as np
import pandas as pd

from .taxonomy import normalize_skill

CANONICAL_TITLES = ["Data Analyst", "Data Scientist", "Software Developer", "QA Engineer",
                    "Business Analyst", "HR Analyst"]
TITLE_ALIASES = {
    "sde": "Software Developer", "software engineer": "Software Developer", "developer": "Software Developer",
    "software dev": "Software Developer", "swe": "Software Developer", "programmer": "Software Developer",
    "qa": "QA Engineer", "quality assurance engineer": "QA Engineer", "tester": "QA Engineer",
    "test engineer": "QA Engineer", "qa analyst": "QA Engineer",
    "ds": "Data Scientist", "ml scientist": "Data Scientist", "ml engineer": "Data Scientist",
    "da": "Data Analyst", "analytics analyst": "Data Analyst", "bi analyst": "Data Analyst",
    "ba": "Business Analyst", "hr": "HR Analyst", "people analyst": "HR Analyst", "hr data analyst": "HR Analyst",
}
LEVEL_TOKENS = re.compile(r"\b(sr|senior|jr|junior|lead|principal|associate|intern|trainee|i{1,3}|iv)\b\.?", re.I)

EDU_ALIASES = {"btech": "B.Tech", "b tech": "B.Tech", "b.tech": "B.Tech", "be": "B.E.", "b.e": "B.E.", "b.e.": "B.E.",
               "bsc": "B.Sc", "b.sc": "B.Sc", "b sc": "B.Sc", "bca": "BCA", "mtech": "M.Tech", "m.tech": "M.Tech",
               "m tech": "M.Tech", "mca": "MCA", "mba": "MBA", "msc": "M.Sc", "m.sc": "M.Sc", "phd": "PhD",
               "ph.d": "PhD", "diploma": "Diploma"}
CITY_ALIASES = {"bangalore": "Bengaluru", "bengaluru": "Bengaluru", "bombay": "Mumbai", "madras": "Chennai",
                "cochin": "Kochi", "sg": "Singapore", "hyd": "Hyderabad", "hyderabad": "Hyderabad"}
STATUS_ALIASES = {"screening": "Under Review", "under review": "Under Review", "interview": "Interview Scheduled",
                  "interview scheduled": "Interview Scheduled", "applied": "Applied", "shortlisted": "Shortlisted",
                  "selected": "Selected", "hired": "Selected", "rejected": "Rejected"}


def standardize_title(raw):
    if pd.isna(raw) or not str(raw).strip():
        return np.nan
    t = re.sub(r"[^a-z0-9 ]", " ", str(raw).lower())
    t = re.sub(r"\s+", " ", LEVEL_TOKENS.sub(" ", t)).strip()
    if t in TITLE_ALIASES:
        return TITLE_ALIASES[t]
    canon = {c.lower(): c for c in CANONICAL_TITLES}
    if t in canon:
        return canon[t]
    close = difflib.get_close_matches(t, list(canon) + list(TITLE_ALIASES), n=1, cutoff=0.75)
    if close:
        return canon.get(close[0]) or TITLE_ALIASES[close[0]]
    return np.nan


def standardize_skills(raw):
    """'sql; Power-BI, pyhton ,Excel' -> 'Excel, Power BI, SQL' (unknowns fuzzy-matched, then dropped)."""
    if pd.isna(raw):
        return ""
    known = {}
    from .taxonomy import SKILLS
    names = {n.lower(): n for n in SKILLS}
    out = set()
    for tok in re.split(r"[,;|\n]", str(raw)):
        tok = tok.strip()
        if not tok:
            continue
        skill = normalize_skill(tok)
        if not skill:
            close = difflib.get_close_matches(tok.lower(), list(names), n=1, cutoff=0.8)
            skill = names[close[0]] if close else None
        if skill:
            out.add(skill)
    return ", ".join(sorted(out))


def _map(series, aliases, canonical=None):
    def f(v):
        if pd.isna(v) or not str(v).strip():
            return np.nan
        key = re.sub(r"\s+", " ", str(v).strip().lower())
        if key in aliases:
            return aliases[key]
        if canonical:
            for c in canonical:
                if c.lower() == key:
                    return c
        return str(v).strip().title() if str(v).islower() else str(v).strip()
    return series.map(f)


def iqr_bounds(s, k=1.5):
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    return q1 - k * iqr, q3 + k * iqr


def clean_candidates(raw):
    r = {"rows_in": int(len(raw)), "steps": []}
    df = raw.copy()
    df.columns = [re.sub(r"\s+", "", c).strip() for c in df.columns]

    # 1. text normalisation ---------------------------------------------------------------------------
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].astype("string").str.strip().replace({"": pd.NA, "nan": pd.NA, "NA": pd.NA, "N/A": pd.NA,
                                                                "null": pd.NA, "-": pd.NA})
    df["CandidateName"] = df["CandidateName"].str.replace(r"\s+", " ", regex=True).str.title()

    # 2. standardise categorical fields ---------------------------------------------------------------
    before = df["JobRole"].nunique()
    df["JobRole"] = df["JobRole"].map(standardize_title)
    r["steps"].append(f"Job titles standardised: {before} raw variants -> {df['JobRole'].nunique()} canonical titles; "
                      f"{int(df['JobRole'].isna().sum())} unmappable")
    df["Education"] = _map(df["Education"], EDU_ALIASES)
    df["City"] = _map(df["City"], CITY_ALIASES)
    df["Status"] = _map(df["Status"], STATUS_ALIASES)
    df["Gender"] = df["Gender"].str.title()
    df["Source"] = df["Source"].str.title().replace({"Linkedin": "LinkedIn", "Company Website": "Company Website"})
    before_sk = df["Skills"].nunique()
    df["Skills"] = df["Skills"].map(standardize_skills)
    r["steps"].append(f"Skills normalised against taxonomy (typos/aliases/ordering): {before_sk} -> {df['Skills'].nunique()} unique strings")

    # 3. dates ------------------------------------------------------------------------------------------
    dt = pd.to_datetime(df["ApplicationDate"], errors="coerce", format="mixed", dayfirst=False)
    bad = int(dt.isna().sum() - df["ApplicationDate"].isna().sum())
    df["ApplicationDate"] = dt
    r["steps"].append(f"ApplicationDate converted to datetime ({bad} unparseable values set to missing)")

    # 4. numeric types & impossible values --------------------------------------------------------------
    for col in ["ExperienceYears", "ResumeScore", "TimeToHireDays"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    invalid_exp = (df["ExperienceYears"] < 0) | (df["ExperienceYears"] > 45)
    invalid_score = (df["ResumeScore"] < 0) | (df["ResumeScore"] > 100)
    df.loc[invalid_exp, "ExperienceYears"] = np.nan
    df.loc[invalid_score, "ResumeScore"] = np.nan
    df.loc[df["TimeToHireDays"] <= 0, "TimeToHireDays"] = np.nan
    r["steps"].append(f"Impossible values blanked: {int(invalid_exp.sum())} experience, {int(invalid_score.sum())} resume score")

    # 5. duplicates -------------------------------------------------------------------------------------
    n0 = len(df)
    df = df.drop_duplicates()
    df["_key"] = df["CandidateName"].str.lower() + "|" + df["JobRole"].astype("string").str.lower() + "|" + \
        df["ApplicationDate"].dt.strftime("%Y-%m-%d").fillna("")
    df["_filled"] = df.notna().sum(axis=1)
    df = df.sort_values("_filled", ascending=False).drop_duplicates("_key").sort_values("CandidateID")
    df = df.drop_duplicates("CandidateID", keep="first").drop(columns=["_key", "_filled"])
    r["duplicates_removed"] = int(n0 - len(df))
    r["steps"].append(f"Duplicate records removed: {r['duplicates_removed']} (exact + same name/role/date + repeated ID)")

    # 6. missing values ---------------------------------------------------------------------------------
    df = df.dropna(subset=["CandidateID", "CandidateName", "JobRole"])
    miss = {}
    for col in ["ExperienceYears", "ResumeScore"]:
        n = int(df[col].isna().sum())
        df[col] = df[col].fillna(df.groupby("JobRole")[col].transform("median")).fillna(df[col].median())
        miss[col] = n
    for col, fill in [("Education", "Unknown"), ("City", "Unknown"), ("Source", "Other"), ("Gender", "Unknown")]:
        miss[col] = int(df[col].isna().sum())
        df[col] = df[col].fillna(fill)
    df["Status"] = df["Status"].fillna("Applied")
    df["ApplicationDate"] = df["ApplicationDate"].fillna(df["ApplicationDate"].median())
    df["ExperienceYears"] = df["ExperienceYears"].round(1)
    df["ResumeScore"] = df["ResumeScore"].round().astype(int)
    df["Shortlisted"] = df["Status"].isin(["Shortlisted", "Interview Scheduled", "Selected"])
    df.loc[df["Status"] != "Selected", "TimeToHireDays"] = np.nan
    r["missing_filled"] = miss
    r["steps"].append("Missing values: numeric -> median of the same job role; categorical -> 'Unknown'/'Other'; "
                      f"counts {miss}")

    # 7. outliers (flag, then winsorise to IQR fences) ---------------------------------------------------
    r["outliers"] = {}
    for col in ["ExperienceYears", "ResumeScore", "TimeToHireDays"]:
        s = df[col].dropna()
        if len(s) < 8:
            continue
        lo, hi = iqr_bounds(s)
        flag = (df[col] < lo) | (df[col] > hi)
        df[col.replace("Years", "").replace("Days", "") + "_Outlier"] = flag.fillna(False)
        r["outliers"][col] = {"lower": round(float(lo), 2), "upper": round(float(hi), 2), "flagged": int(flag.sum())}
        df[col] = df[col].clip(lo, hi) if col == "TimeToHireDays" else df[col]
    r["steps"].append(f"Outliers flagged with the 1.5xIQR rule: { {k: v['flagged'] for k, v in r['outliers'].items()} }")

    df["ApplicationMonth"] = df["ApplicationDate"].dt.to_period("M").astype(str)
    df = df.reset_index(drop=True)
    r["rows_out"] = int(len(df))
    return df, r
