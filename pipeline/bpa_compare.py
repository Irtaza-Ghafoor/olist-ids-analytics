"""Before/after optimization summary: official Tabular Editor BPA counts, extra custom model checks, VertiPaq size and timings."""
import json, os, re
import pandas as pd, matplotlib.pyplot as plt
import style
style.apply()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIM = {"before": f"{ROOT}/PowerBI_before/Olist Before.SemanticModel/model.bim",
       "after": f"{ROOT}/PowerBI/Olist Analytics.SemanticModel/model.bim"}

def rules(m):
    T = m["model"]["tables"]; R = m["model"].get("relationships", [])
    cols = [(t["name"], c) for t in T for c in t.get("columns", [])]
    meas = [(t["name"], x) for t in T for x in t.get("measures", [])]
    keyish = lambda n: n.endswith("_id") or n.endswith("_key")
    out = {
        "[Perf] Avoid bi-directional relationships": [r["name"] for r in R if r.get("crossFilteringBehavior") == "bothDirections"],
        "[Perf] Avoid many-to-many relationships": [r["name"] for r in R if r.get("fromCardinality") == "many" and r.get("toCardinality") == "many"],
        "[Perf] Disable auto date/time": [a["value"] for a in m["model"].get("annotations", []) if a["name"] == "__PBI_TimeIntelligenceEnabled" and a["value"] == "1"],
        "[Perf] Relationship keys should be integer": [f'{r["fromTable"]}[{r["fromColumn"]}]' for r in R
            for t, c in cols if t == r["fromTable"] and c["name"] == r["fromColumn"] and c.get("dataType") == "string"],
        "[Perf] Remove unused high-cardinality text (free-text/comments, geolocation)": [f"{t}[{c['name']}]" for t, c in cols
            if re.search(r"comment|message|title|geolocation_(lat|lng)", c["name"])],
        "[Perf] Avoid FILTER(table) inside measures": [x["name"] for _, x in meas if re.search(r"FILTER\s*\(\s*'?(?!t\b)\w+'?\s*,", x["expression"] if isinstance(x["expression"], str) else " ".join(x["expression"]))],
        "[DAX] Use DIVIDE instead of /": [x["name"] for _, x in meas if re.search(r"\)\s*/\s*[A-Z\[]", x["expression"] if isinstance(x["expression"], str) else " ".join(x["expression"]))],
        "[Format] Hide foreign/surrogate key columns": [f"{t}[{c['name']}]" for t, c in cols if keyish(c["name"]) and not c.get("isHidden")],
        "[Format] Numeric columns should not summarize by default": [f"{t}[{c['name']}]" for t, c in cols
            if c.get("dataType") in ("int64", "double") and c.get("summarizeBy", "sum") != "none" and not c.get("isHidden")],
        "[Format] Measures need a format string": [x["name"] for _, x in meas if not x.get("formatString") and x["name"] not in ("Headline", "Data Note")],
        "[Format] Measures need a description": [x["name"] for _, x in meas if not x.get("description")],
        "[Format] Organise measures in display folders": [x["name"] for _, x in meas if not x.get("displayFolder") or x.get("displayFolder") == "m"],
        "[Model] Date table marked / dedicated date dimension": [] if any(t["name"].startswith("dim_date") for t in T) else ["no date table"],
        "[Security] Row-level security defined": [] if m["model"].get("roles") else ["no roles"],
    }
    return out

rows = []
for k, p in BIM.items():
    for rule, hits in rules(json.load(open(p, encoding="utf-8-sig"))).items():
        rows.append({"rule": rule, "model": k, "violations": len(hits), "examples": "; ".join(map(str, hits[:4]))})
df = pd.DataFrame(rows)
wide = df.pivot(index="rule", columns="model", values="violations")[["before", "after"]]
df.to_csv(f"{ROOT}/reports/bpa_results.csv", index=False)
print(wide.to_string()); print("TOTAL", wide.sum().to_dict())

# Official Microsoft BPA rules (Tabular Editor 2 CLI: TabularEditor.exe model.bim -A BPARules.json -V)
def official(path):
    hits = re.findall(r'violates rule "(.+)"', open(path, encoding="utf-8", errors="ignore").read())
    return len(hits), len(set(hits)), pd.Series(hits).value_counts().to_dict() if hits else {}
OFF = {k: official(f"{ROOT}/reports/bpa_official_{k}.txt") for k in ("before", "after")}
print("OFFICIAL BPA", {k: v[:2] for k, v in OFF.items()})

perf = json.load(open(f"{ROOT}/reports/perf_before_after.json", encoding="utf-8-sig"))
P = {x["model"]: x for x in perf}
summary = {"size_mb": {k: P[k]["size_mb"] for k in P}, "query_ms": {k: P[k]["query_ms"] for k in P},
           "bpa_total": {k: OFF[k][0] for k in OFF}, "bpa_rules_failed": {k: OFF[k][1] for k in OFF},
           "bpa_official_by_rule_before": OFF["before"][2],
           "custom_checks_total": {k: int(v) for k, v in wide.sum().items()},
           "bidirectional": {k: P[k]["bidirectional"] for k in P}, "many_to_many": {k: P[k]["many_to_many"] for k in P}}
json.dump(summary, open(f"{ROOT}/reports/optimization_summary.json", "w"), indent=2)

fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
ax[0].bar(["Before", "After"], [P["before"]["size_mb"], P["after"]["size_mb"]], color=[style.CORAL, style.TEAL])
ax[0].set_title("VertiPaq model size (MB)")
for i, v in enumerate([P["before"]["size_mb"], P["after"]["size_mb"]]): ax[0].text(i, v, f"{v:.1f} MB", ha="center", va="bottom", fontweight="bold")
qs = list(P["after"]["query_ms"].keys()); x = range(len(qs))
b = [max(P["before"]["query_ms"][q], 0) for q in qs]; a = [P["after"]["query_ms"][q] for q in qs]
ax[1].bar([i - .2 for i in x], b, .4, color=style.CORAL, label="Before"); ax[1].bar([i + .2 for i in x], a, .4, color=style.TEAL, label="After")
ax[1].set_xticks(list(x)); ax[1].set_xticklabels([q.split(" ", 1)[1] for q in qs], rotation=15)
ax[1].set_title("Cold-cache DAX query time (ms, median of 3)"); ax[1].legend()
for i, q in enumerate(qs):
    if P["before"]["query_ms"][q] < 0: ax[1].text(i - .2, 10, "ERROR\n(M:M breaks\nRELATED)", ha="center", color=style.CORAL, fontsize=8)
ax[2].bar(["Before", "After"], [summary["bpa_total"]["before"], summary["bpa_total"]["after"]], color=[style.CORAL, style.TEAL])
ax[2].set_title("Official BPA violations (Tabular Editor)")
for i, v in enumerate([summary["bpa_total"]["before"], summary["bpa_total"]["after"]]): ax[2].text(i, v, str(v), ha="center", va="bottom", fontweight="bold")
fig.suptitle("Optimization: naive draft model vs. optimized star schema", fontweight="bold")
style.save(fig, "10_optimization_before_after")
print(json.dumps(summary, indent=1))
