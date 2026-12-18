import json
import sys
import tempfile
from pathlib import Path
from statistics import mean
from time import perf_counter

from qualify import Facts, extract
from sample import dataset, payload
from workflow import connect, run

LABELS = ["Hot", "Warm", "Cold"]


def evaluate(path, model, version):
    fixtures = json.loads(Path("fixtures.json").read_text())[version]
    results = []
    fields = list(Facts.model_fields)
    for i, row in enumerate(dataset(), 1):
        def replay(text, v, m, repair):
            return json.dumps(dict.fromkeys(fields) | dict(zip(fields, fixtures[str(i)])))

        start = perf_counter()
        obj = payload(i, row["text"], bool(i % 2))
        options = dict(model=model, version=version)
        if model == "replay":
            options["extractor"] = lambda *args: extract(*args, call=replay)
        lead = run(obj, path, **options)
        ms = (perf_counter() - start) * 1000
        errors = [k for k in fields if (lead["facts"][k] or "") != row[k]]
        results.append(dict(case=i, expected=row["score"], predicted=lead["score"],
                            expected_action=row["action"], action=lead["action"],
                            field_errors=errors, ms=round(ms, 3), facts=lead["facts"]))
    db = connect(path)

    def counts():
        return [db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("leads","outbox")]

    before = counts()
    checks = []
    for i, ig in [(1, True), (7, False), (3, False)]:
        out = run(payload(i, dataset()[i-1]["text"], ig), path, **options)
        checks.append(out["id"] == i and out["action"] == ("Replay" if i == 1 else "Duplicate")
                      and counts() == before)
    failures = db.execute("SELECT count(*) FROM errors").fetchone()[0]
    db.close()
    matrix = [[sum(r["expected"] == a and r["predicted"] == b for r in results)
               for b in LABELS] for a in LABELS]
    metrics = {}
    for j,label in enumerate(LABELS):
        tp = matrix[j][j]
        metrics[label] = dict(precision=tp / max(1,sum(x[j] for x in matrix)),
                              recall=tp / max(1,sum(matrix[j])))
    return dict(model=model, prompt=version, matrix=matrix, metrics=metrics,
                accuracy=mean(r["expected"] == r["predicted"] for r in results),
                routing=mean(r["expected_action"] == r["action"] for r in results),
                fields=1 - sum(len(r["field_errors"]) for r in results)/(len(fields)*len(results)),
                duplicates=checks, errors=failures, mean_ms=mean(r["ms"] for r in results),
                api_usd_per_lead=0, rows=results)


def report(runs):
    lines = ["# Workflow evaluation", "",
             "37 unique enquiries, three separate identity checks. Both channels use the same six-field truth set. Exact matches include nulls. Routing compares the final action. Timing includes local SQLite writes. Local API fees are zero, excluding compute.", "",
             "Mode | Prompt | Accuracy | Hot recall | Fields | Routing | Dedupe | Mean ms | Errors",
             "---|---|---|---|---|---|---|---|---"]
    for r in runs:
        lines.append(f"{r['model']} | {r['prompt']} | {r['accuracy']:.1%} | {r['metrics']['Hot']['recall']:.1%} | {r['fields']:.1%} | {r['routing']:.1%} | {sum(r['duplicates'])}/3 | {r['mean_ms']:.2f} | {r['errors']}")
    if runs[0]["model"] == "replay":
        lines += ["", "**Scope.** Codex produced two example extraction sets in the same conversation as the labels. They are editable fixtures, not blind inference or independent tests. Replay times exclude generation. The rules row uses no LLM. Run a fresh comparison before drawing conclusions about a deployed model."]
    for r in runs:
        lines += ["", f"## {r['model']} / {r['prompt']}", "",
                  "Actual | Hot | Warm | Cold | Precision | Recall", "---|---|---|---|---|---"]
        for label, counts in zip(LABELS, r["matrix"]):
            m = r["metrics"][label]
            lines.append(f"{label} | " + " | ".join(map(str,counts)) + f" | {m['precision']:.1%} | {m['recall']:.1%}")
        lines += ["", "### Score and route misses", ""]
        for item in r["rows"]:
            if item["predicted"] != item["expected"] or item["expected_action"] != item["action"]:
                lines.append("- Case {case} expected {expected} / {expected_action}, got {predicted} / {action}. Field differences {field_errors}.".format(**item))
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    model = sys.argv[1] if len(sys.argv)>1 else "replay"
    with tempfile.TemporaryDirectory() as folder:
        runs = [evaluate(Path(folder)/f"{v}.db", model, v) for v in ("v1","v2")]
        runs.append(evaluate(Path(folder)/"rules.db", "rules", "v2"))
    prefix = "results" if model == "replay" else "live"
    Path(prefix+".json").write_text(json.dumps(runs,indent=2), encoding="utf8")
    Path(prefix+".md").write_text(report(runs), encoding="utf8")
    print(report(runs))

