# PFT - Verification Queue Triage Adapter

Compact, read-only adapter that joins sanitized verification-queue rows with
precomputed verification dossier verdicts and emits one sorted reviewer queue
snapshot.

This sits above the existing verification dossier work. It performs batch
triage only: it is not a verifier, reward engine, task router, or live state
modifier, and it does not claim live reward decisions.

## Input Shapes

Minimal sanitized queue row:

```json
{
  "queue_id": "vq-approve-001",
  "task_id": "PFT-QUEUE-APPROVE-001",
  "submitted_at_utc": "2026-05-29T18:00:00Z",
  "status": "queued",
  "task_area": "verification_dossier",
  "evidence_ref": "fixture://evidence/approve-ready"
}
```

Minimal precomputed dossier verdict:

```json
{
  "task_id": "PFT-QUEUE-APPROVE-001",
  "verdict": "approve",
  "reason_codes": [],
  "evidence_complete": true
}
```

Supported queue statuses are `queued`, `in_review`, `needs_evidence`, and
`blocked`. Supported dossier verdicts are `approve`, `investigate`, `reject`,
and `unknown`.

## Triage Output

The CLI emits a single deterministic JSON snapshot containing:

- `priority` and `priority_score`
- `triage_verdict`
- explicit `reason_codes`
- queue status, task area, age, dossier verdict, and evidence reference

The snapshot is sorted by descending priority score and includes `read_only:
true` plus `mutation_scope: "none"`.

## Fixture Coverage

Included fixtures cover:

- approve-ready
- investigate
- stale or blocked
- missing evidence

No fixture connects to live Post Fiat systems.

## Run Locally

```powershell
python -m verification_queue_triage.cli
```

Write the same snapshot to disk:

```powershell
python -m verification_queue_triage.cli --out outputs/queue_snapshot.json
```

Run tests:

```powershell
python -m unittest discover -s tests
```
