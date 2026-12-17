"""Creates a deliberately messy copy of the dataset to demonstrate the cleaning pipeline.

    python analytics/make_dirty_data.py   ->  data/raw/candidates_raw_dirty.csv
"""
import os
import random

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rng = random.Random(7)
df = pd.read_csv(os.path.join(ROOT, "data/raw/candidates_original.csv"))

title_noise = {"Data Analyst": ["data analyst", "Sr. Data Analyst", "Data Analyst II", "BI Analyst"],
               "Software Developer": ["SDE", "Software Engineer", "software developer", "Jr Developer"],
               "QA Engineer": ["QA", "Tester", "qa engineer", "Quality Assurance Engineer"],
               "Data Scientist": ["DS", "data scientist", "Senior Data Scientist"],
               "Business Analyst": ["Business analyst", "BA", "Sr Business Analyst"],
               "HR Analyst": ["hr analyst", "People Analyst", "HR  Analyst"]}
for i in df.sample(frac=0.25, random_state=1).index:
    df.loc[i, "JobRole"] = rng.choice(title_noise[df.loc[i, "JobRole"]])
for i in df.sample(frac=0.15, random_state=2).index:
    sk = df.loc[i, "Skills"].split(", ")
    rng.shuffle(sk)
    df.loc[i, "Skills"] = rng.choice([", ", " ; ", ",", " | "]).join(s.lower() if rng.random() < .4 else s for s in sk)
df.loc[df.sample(20, random_state=3).index, "Skills"] = df.loc[df.sample(20, random_state=3).index, "Skills"].str.replace("Python", "pyhton").str.replace("Power BI", "PowerBI")
df["ApplicationDate"] = df["ApplicationDate"].astype(object)
for i in df.sample(frac=0.2, random_state=4).index:
    d = pd.Timestamp(df.loc[i, "ApplicationDate"])
    df.loc[i, "ApplicationDate"] = rng.choice([d.strftime("%d/%m/%Y"), d.strftime("%d %b %Y"), d.strftime("%Y/%m/%d")])
df.loc[df.sample(25, random_state=5).index, "ExperienceYears"] = np.nan
df.loc[df.sample(18, random_state=6).index, "ResumeScore"] = np.nan
df.loc[df.sample(8, random_state=7).index, "City"] = np.nan
df.loc[df.sample(5, random_state=8).index, "ExperienceYears"] = [-1, 35, 60, 28, 99]
df.loc[df.sample(4, random_state=9).index, "ResumeScore"] = [150, -5, 120, 0]
df["City"] = df["City"].replace({"Bengaluru": "Bangalore"}).where(~df.sample(frac=.5, random_state=10).index.to_series().reindex(df.index).notna() | df["City"].isna(), df["City"])
df["Education"] = df["Education"].replace({"B.Tech": "BTech", "M.Tech": "mtech", "B.E.": "BE"})
df["CandidateName"] = [n.upper() if rng.random() < .05 else (" " + n + " " if rng.random() < .05 else n) for n in df["CandidateName"]]
df = pd.concat([df, df.sample(24, random_state=11)], ignore_index=True)                        # exact duplicates
df = pd.concat([df, df.sample(10, random_state=12).assign(CandidateID=lambda x: x.CandidateID + "-DUP")], ignore_index=True)
out = os.path.join(ROOT, "data/raw/candidates_raw_dirty.csv")
df.sample(frac=1, random_state=13).to_csv(out, index=False)
print(f"wrote {out}  ({len(df)} rows)")
