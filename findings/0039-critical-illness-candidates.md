# 0039 — How many devices mention a critical illness condition

**Checked 2027-01-02** in a Claude Code session on the maintainer's Mac. It read the live tables and wrote
nothing. It sizes the plan in
[the Issue 6 handoff](../docs/handoffs/issue-6-critical-illness.md).

**354 of 1,709 devices mention one of the terms below.** They are candidates. Nobody has judged whether any of them
matters to critical illness cover.

## The search

Over `intended_use_text` in `silver_intended_use`, ignoring case, one count per device. 1,604 devices have a
statement. The 105 without one are 43 cleared through 510(k), 40 De Novo and 22 PMA.

| Group | Devices | 2024 to 2026 |
|---|---|---|
| `cancer` | 200 | 110 |
| `stroke` | 73 | 30 |
| `coronary` | 44 | 22 |
| `valve_aorta` | 27 | 20 |
| `kidney` | 15 | 7 |
| `neuro` | 15 | 6 |
| `heart_attack` | 8 | 3 |
| `eye` | 7 | 2 |

Save this as a script and run it with `uv run python`:

```python
import re
from registry import tables
from registry.config.settings import Settings
from registry.spark_session import get_spark

TERMS = {
    "cancer": r"\b(cancer|carcinoma|malignan\w*|tumou?r|neoplas\w*|lesions? suspicious"
    r"|lung nodules?|pulmonary nodules?|polyps?|adenoma)",
    "stroke": r"(stroke|large vessel occlusion|\blvo\b|intracranial h\w*|cerebral infarct"
    r"|ischemic (?:core|lesion))",
    "coronary": r"(coronary (?:artery )?(?:stenosis|disease|plaque)|fractional flow|ffr)",
    "valve_aorta": r"(aortic stenosis|mitral regurg|valv\w+ disease|aortic aneurysm|aortic dissection)",
    "kidney": r"(kidney|renal failure|glomerul)",
    "neuro": r"(alzheimer|dementia|amyloid|multiple sclerosis|parkinson)",
    "heart_attack": r"(myocardial infarction|acute coronary|heart attack|stemi|occlusion mi)",
    "eye": r"(diabetic retinopathy|glaucoma|macular)",
}
settings = Settings()
spark = get_spark(settings)
year = {
    r.submission_number: r.decision_date.year
    for r in tables.read_table(spark, settings, "silver_devices").collect()
}
text = {
    r.submission_number: r.intended_use_text or ""
    for r in tables.read_table(spark, settings, "silver_intended_use").collect()
    if r.submission_number in year
}
found = {k: {s for s, t in text.items() if re.search(p, t, re.I)} for k, p in TERMS.items()}
for name, hits in found.items():
    print(name, len(hits), sum(year[s] >= 2024 for s in hits))
print("any", len(set().union(*found.values())))
```

The product-code counts in the handoff are `silver_devices` rows by `product_code`.

## Known faults

- `tumour` also matches scanners and radiotherapy planning. `amyloid` matches cardiac amyloidosis.
- A device that describes its use without naming the condition is missed.
- No hit was read to judge it, so the share of false matches is unknown. Step 2 of the plan measures it.
