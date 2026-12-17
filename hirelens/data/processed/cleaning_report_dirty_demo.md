# Data cleaning report

Source: `candidates_raw_dirty.csv`  
Rows in: **534** -> rows out: **500**

- Job titles standardised: 27 raw variants -> 6 canonical titles; 0 unmappable
- Skills normalised against taxonomy (typos/aliases/ordering): 493 -> 408 unique strings
- ApplicationDate converted to datetime (0 unparseable values set to missing)
- Impossible values blanked: 3 experience, 3 resume score
- Duplicate records removed: 34 (exact + same name/role/date + repeated ID)
- Missing values: numeric -> median of the same job role; categorical -> 'Unknown'/'Other'; counts {'ExperienceYears': 27, 'ResumeScore': 21, 'Education': 0, 'City': 8, 'Source': 0, 'Gender': 0}
- Outliers flagged with the 1.5xIQR rule: {'ExperienceYears': 2, 'ResumeScore': 1, 'TimeToHireDays': 0}

## Outlier fences (1.5 x IQR)

| Column | Lower | Upper | Flagged |
|---|---|---|---|
| ExperienceYears | -3.5 | 8.5 | 2 |
| ResumeScore | 34.0 | 98.0 | 1 |
| TimeToHireDays | -8.5 | 51.5 | 0 |
