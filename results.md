# Workflow evaluation

37 unique enquiries, three separate identity checks. Both channels use the same six-field truth set. Exact matches include nulls. Routing compares the final action. Timing includes local SQLite writes. Local API fees are zero, excluding compute.

Mode | Prompt | Accuracy | Hot recall | Fields | Routing | Dedupe | Mean ms | Errors
---|---|---|---|---|---|---|---|---
replay | v1 | 83.8% | 88.9% | 95.5% | 83.8% | 3/3 | 15.22 | 0
replay | v2 | 94.6% | 100.0% | 97.3% | 94.6% | 3/3 | 15.17 | 0
rules | v2 | 94.6% | 100.0% | 97.7% | 94.6% | 3/3 | 12.82 | 0

**Scope.** Codex produced two example extraction sets in the same conversation as the labels. They are editable fixtures, not blind inference or independent tests. Replay times exclude generation. The rules row uses no LLM. Run a fresh comparison before drawing conclusions about a deployed model.

## replay / v1

Actual | Hot | Warm | Cold | Precision | Recall
---|---|---|---|---|---
Hot | 8 | 1 | 0 | 100.0% | 88.9%
Warm | 0 | 7 | 5 | 87.5% | 58.3%
Cold | 0 | 0 | 16 | 76.2% | 100.0%

### Score and route misses

- Case 11 expected Warm / Followed up, got Cold / Review. Field differences ['need'].
- Case 24 expected Warm / Followed up, got Cold / Review. Field differences ['need'].
- Case 33 expected Warm / Followed up, got Cold / Review. Field differences ['need'].
- Case 35 expected Warm / Followed up, got Cold / Review. Field differences ['need'].
- Case 36 expected Hot / Invited, got Warm / Followed up. Field differences ['timeline'].
- Case 37 expected Warm / Followed up, got Cold / Review. Field differences ['need'].

## replay / v2

Actual | Hot | Warm | Cold | Precision | Recall
---|---|---|---|---|---
Hot | 9 | 0 | 0 | 100.0% | 100.0%
Warm | 0 | 10 | 2 | 100.0% | 83.3%
Cold | 0 | 0 | 16 | 88.9% | 100.0%

### Score and route misses

- Case 24 expected Warm / Followed up, got Cold / Review. Field differences ['need'].
- Case 35 expected Warm / Followed up, got Cold / Review. Field differences ['need'].

## rules / v2

Actual | Hot | Warm | Cold | Precision | Recall
---|---|---|---|---|---
Hot | 9 | 0 | 0 | 100.0% | 100.0%
Warm | 0 | 10 | 2 | 100.0% | 83.3%
Cold | 0 | 0 | 16 | 88.9% | 100.0%

### Score and route misses

- Case 24 expected Warm / Followed up, got Cold / Review. Field differences ['need'].
- Case 35 expected Warm / Followed up, got Cold / Review. Field differences ['need'].
