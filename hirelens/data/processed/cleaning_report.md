# Data cleaning report

Source: `candidates_original.csv`  
Rows in: **500** -> rows out: **500**

- Job titles standardised: 6 raw variants -> 6 canonical titles; 0 unmappable
- Skills normalised against taxonomy (typos/aliases/ordering): 490 -> 408 unique strings
- ApplicationDate converted to datetime (0 unparseable values set to missing)
- Impossible values blanked: 0 experience, 0 resume score
- Duplicate records removed: 0 (exact + same name/role/date + repeated ID)
- Missing values: numeric -> median of the same job role; categorical -> 'Unknown'/'Other'; counts {'ExperienceYears': 0, 'ResumeScore': 0, 'Education': 0, 'City': 0, 'Source': 0, 'Gender': 0}
- Outliers flagged with the 1.5xIQR rule: {'ExperienceYears': 0, 'ResumeScore': 0, 'TimeToHireDays': 0}

## Outlier fences (1.5 x IQR)

| Column | Lower | Upper | Flagged |
|---|---|---|---|
| ExperienceYears | -3.5 | 8.5 | 0 |
| ResumeScore | 32.5 | 100.5 | 0 |
| TimeToHireDays | -8.5 | 51.5 | 0 |
