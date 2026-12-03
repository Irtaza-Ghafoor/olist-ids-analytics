"""Build the submission zip: every file in the repo (tracked or new, minus .gitignore'd), plus the raw archive.zip."""
import os, subprocess, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "Irtaza_Ahmed_03-168252-007_Olist_IDS_A3A4.zip")
files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                       capture_output=True, text=True, check=True).stdout.splitlines()
files = [f for f in files if os.path.isfile(os.path.join(ROOT, f))] + ["archive.zip"]
if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(set(files)):
        z.write(os.path.join(ROOT, f), "Olist_IDS_Irtaza_Ahmed/" + f)
print(f"{len(set(files))} files -> {OUT} ({os.path.getsize(OUT)/1e6:.1f} MB)")
