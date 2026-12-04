"""Build the clean teacher-facing submission zip on the Desktop.

Layout:
  00_README_Submission.md, LINKS.txt          (links + map of deliverables)
  1_/2_/3_ memo, appendix, deck (PDF + source) (deliverables 4 and 5)
  5_AI_use_log.md
  4_Project/                                   (repo: notebooks, pipeline, PowerBI PBIP, Gold data, reports, docs, fabric)
Left out: raw archive.zip + data/bronze + data/silver (rebuildable from Kaggle), personal viva notes, old zips.
"""
import os, subprocess, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESKTOP = os.path.dirname(ROOT)
OUT = os.path.join(DESKTOP, "Irtaza_Ahmed_03-168252-007_IDS_A3A4_Submission.zip")
TOP = "Irtaza_Ahmed_03-168252-007_IDS_A3A4/"

LINKS = """Irtaza Ahmed - 03-168252-007 - IDS Assignment 3+4 (Olist, Track 4 Data Science)

GitHub repository : https://github.com/Irtaza-Ghafoor/olist-ids-analytics
Fabric workspace  : https://app.fabric.microsoft.com/groups/ca5894ce-0a88-4245-8d78-c94126be9571
                    (Olist-IDS-IrtazaAhmed: Lakehouse olist_lakehouse, notebook nb_bronze_to_delta,
                     Data pipeline pl_ingest_bronze)
Dataset (Kaggle)  : https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

Start with 00_README_Submission.md.
"""

EXCLUDE_PREFIX = ("data/bronze/", "data/silver/", "deliverables/4_Viva_Notes")
EXCLUDE_EXACT = {"archive.zip", "docs/SUBMISSION_README.md"}

files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                       capture_output=True, text=True, check=True).stdout.splitlines()
files = sorted({f for f in files if os.path.isfile(os.path.join(ROOT, f))
                and not f.startswith(EXCLUDE_PREFIX) and f not in EXCLUDE_EXACT
                and not f.endswith((".zip", ".bak"))})
# Gold parquet must be present for the Power BI refresh even if git-ignored
for f in os.listdir(os.path.join(ROOT, "data", "gold")):
    p = "data/gold/" + f
    if p not in files:
        files.append(p)

if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(ROOT, "docs", "SUBMISSION_README.md"), TOP + "00_README_Submission.md")
    z.writestr(TOP + "LINKS.txt", LINKS)
    for f in os.listdir(os.path.join(ROOT, "deliverables")):
        if f[0] in "123" and f.endswith((".pdf", ".docx", ".pptx")):
            z.write(os.path.join(ROOT, "deliverables", f), TOP + f)
    z.write(os.path.join(ROOT, "AI_use_log.md"), TOP + "5_AI_use_log.md")
    for f in files:
        z.write(os.path.join(ROOT, f), TOP + "4_Project/" + f)
print(f"{len(files)} project files -> {OUT} ({os.path.getsize(OUT)/1e6:.1f} MB)")
