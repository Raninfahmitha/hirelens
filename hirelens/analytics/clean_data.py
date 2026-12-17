"""Run the cleaning pipeline from the command line.

    python analytics/clean_data.py [raw.csv]   ->  data/processed/candidates_clean.csv + cleaning_report.md
"""
import json
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from app.cleaning import clean_candidates  # noqa: E402

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data/raw/candidates_original.csv")
raw = pd.read_csv(src)
clean, report = clean_candidates(raw)
out_dir = os.path.join(ROOT, "data/processed")
os.makedirs(out_dir, exist_ok=True)
clean.to_csv(os.path.join(out_dir, "candidates_clean.csv"), index=False)
with open(os.path.join(out_dir, "cleaning_report.md"), "w") as fh:
    fh.write(f"# Data cleaning report\n\nSource: `{os.path.basename(src)}`  \nRows in: **{report['rows_in']}** -> rows out: **{report['rows_out']}**\n\n")
    fh.writelines(f"- {s}\n" for s in report["steps"])
    fh.write("\n## Outlier fences (1.5 x IQR)\n\n| Column | Lower | Upper | Flagged |\n|---|---|---|---|\n")
    fh.writelines(f"| {c} | {v['lower']} | {v['upper']} | {v['flagged']} |\n" for c, v in report["outliers"].items())
print(json.dumps({k: report[k] for k in ("rows_in", "rows_out", "duplicates_removed")}, indent=1))
print("\n".join("- " + s for s in report["steps"]))
