"""
Build the downloadable synthetic-cohort bundle (CSVs + docs + zip).

Run:  python build_download.py
Writes to ~/synthetic-cohort-500/.
"""

import shutil
import zipfile
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from cohort_gen import make_patients, make_daily, public_patients  # noqa: E402

N = 500
OUT = Path.home() / "synthetic-cohort-500"
OUT.mkdir(exist_ok=True)
HERE = Path(__file__).resolve().parent

patients = make_patients(N)
pub = public_patients(patients)
daily = make_daily(patients)
combined = daily.merge(pub, on="patient_id", how="left")

pub.to_csv(OUT / "patients.csv", index=False)
daily.to_csv(OUT / "daily_metrics.csv", index=False)
combined.to_csv(OUT / "cohort_combined.csv", index=False)

for doc in ["CONSIDERATIONS.md", "DATA_DICTIONARY.md"]:
    if (HERE / doc).exists():
        shutil.copy(HERE / doc, OUT / doc)

with zipfile.ZipFile(OUT / "synthetic_cohort_500.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in ["patients.csv", "daily_metrics.csv", "cohort_combined.csv",
              "DATA_DICTIONARY.md", "CONSIDERATIONS.md"]:
        if (OUT / f).exists():
            z.write(OUT / f, f)

print(f"Wrote to {OUT}")
for f in sorted(OUT.iterdir()):
    print(f"  {f.stat().st_size/1e6:6.2f} MB  {f.name}")
