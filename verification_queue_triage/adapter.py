"""Read-only triage adapter for sanitized verification queue fixtures."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any


NOW_UTC = datetime(2026, 5, 30, 0, 0, tzinfo=UTC)
STALE_AFTER_HOURS = 72

STATUS_WEIGHTS = {
    "blocked": 55,
    "needs_evidence": 45,
    "queued": 25,
    "in_review": 15,
}

AREA_WEIGHTS = {
    "validator_reliability": 16,
    "reward_evidence": 14,
    "verification_dossier": 12,
    "task_contract": 10,
    "general": 4,
}

DOSSIER_WEIGHTS = {
    "reject": 38,
    "investigate": 30,
    "approve": -8,
    "unknown": 20,
}


@dataclass(frozen=True)
class QueueRow:
    """Minimal sanitized verification queue row."""

    queue_id: str
    task_id: str
    submitted_at_utc: datetime
    status: str
    task_area: str
    evidence_ref: str | None = None

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "QueueRow":
        return cls(
            queue_id=str(payload.get("queue_id") or "unknown-queue"),
            task_id=str(payload.get("task_id") or "unknown-task"),
            submitted_at_utc=parse_utc(payload.get("submitted_at_utc")),
            status=normalize(payload.get("status"), "queued"),
            task_area=normalize(payload.get("task_area"), "general"),
            evidence_ref=optional_str(payload.get("evidence_ref")),
        )


@dataclass(frozen=True)
class DossierVerdict:
    """Minimal precomputed dossier verdict consumed by the triage adapter."""

    task_id: str
    verdict: str
    reason_codes: tuple[str, ...]
    evidence_complete: bool

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "DossierVerdict":
        return cls(
            task_id=str(payload.get("task_id") or "unknown-task"),
            verdict=normalize(payload.get("verdict"), "unknown"),
            reason_codes=tuple(str(code).strip() for code in payload.get("reason_codes", []) if str(code).strip()),
            evidence_complete=bool(payload.get("evidence_complete", False)),
        )


def parse_utc(value: Any) -> datetime:
    if not value:
        return NOW_UTC
    raw = str(value).replace("Z", "+00:00")
    parsed = datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def normalize(value: Any, default: str) -> str:
    text = str(value or default).strip().lower().replace("-", "_").replace(" ", "_")
    return text or default


def optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def age_hours(row: QueueRow, now: datetime = NOW_UTC) -> int:
    return max(0, int((now - row.submitted_at_utc).total_seconds() // 3600))


def age_weight(hours: int) -> int:
    if hours >= 168:
        return 34
    if hours >= STALE_AFTER_HOURS:
        return 24
    if hours >= 24:
        return 12
    return 4


def priority_label(score: int) -> str:
    if score >= 100:
        return "urgent"
    if score >= 70:
        return "high"
    if score >= 40:
        return "medium"
    return "low"


def triage_verdict(row: QueueRow, dossier: DossierVerdict | None, hours: int) -> str:
    dossier_verdict = dossier.verdict if dossier else "missing"
    if row.status == "blocked":
        return "blocked"
    if not dossier or not dossier.evidence_complete or row.status == "needs_evidence":
        return "missing_evidence"
    if dossier_verdict == "reject":
        return "investigate"
    if hours >= STALE_AFTER_HOURS:
        return "stale_review"
    if dossier_verdict == "approve":
        return "approve_ready"
    return "investigate"


def reason_codes(row: QueueRow, dossier: DossierVerdict | None, hours: int) -> list[str]:
    codes: list[str] = []

    def add(code: str) -> None:
        if code not in codes:
            codes.append(code)

    add(f"STATUS_{row.status.upper()}")
    add(f"AREA_{row.task_area.upper()}")

    if hours >= 168:
        add("AGE_7D_PLUS")
    elif hours >= STALE_AFTER_HOURS:
        add("AGE_72H_PLUS")
    elif hours >= 24:
        add("AGE_24H_PLUS")
    else:
        add("AGE_UNDER_24H")

    if not dossier:
        add("DOSSIER_MISSING")
    else:
        add(f"DOSSIER_{dossier.verdict.upper()}")
        for code in dossier.reason_codes:
            add(f"DOSSIER_REASON_{normalize(code, 'unknown').upper()}")
        if not dossier.evidence_complete:
            add("MISSING_EVIDENCE")

    if row.status == "blocked":
        add("QUEUE_BLOCKED")
    if row.status == "needs_evidence" or not row.evidence_ref:
        add("MISSING_QUEUE_EVIDENCE_REF")

    return codes


def triage_item(row: QueueRow, dossier: DossierVerdict | None, now: datetime = NOW_UTC) -> dict[str, Any]:
    hours = age_hours(row, now)
    dossier_verdict = dossier.verdict if dossier else "unknown"
    score = (
        STATUS_WEIGHTS.get(row.status, STATUS_WEIGHTS["queued"])
        + AREA_WEIGHTS.get(row.task_area, AREA_WEIGHTS["general"])
        + DOSSIER_WEIGHTS.get(dossier_verdict, DOSSIER_WEIGHTS["unknown"])
        + age_weight(hours)
    )
    codes = reason_codes(row, dossier, hours)

    return {
        "queue_id": row.queue_id,
        "task_id": row.task_id,
        "priority": priority_label(score),
        "priority_score": score,
        "triage_verdict": triage_verdict(row, dossier, hours),
        "reason_codes": codes,
        "age_hours": hours,
        "submitted_at_utc": row.submitted_at_utc.isoformat().replace("+00:00", "Z"),
        "status": row.status,
        "task_area": row.task_area,
        "dossier_verdict": dossier_verdict,
        "evidence_ref": row.evidence_ref,
    }


def build_queue_snapshot(
    queue_rows: list[QueueRow],
    dossier_verdicts: list[DossierVerdict],
    now: datetime = NOW_UTC,
) -> dict[str, Any]:
    dossiers_by_task_id = {dossier.task_id: dossier for dossier in dossier_verdicts}
    items = [triage_item(row, dossiers_by_task_id.get(row.task_id), now) for row in queue_rows]
    items.sort(key=lambda item: (-item["priority_score"], item["submitted_at_utc"], item["queue_id"]))
    for position, item in enumerate(items, start=1):
        item["review_rank"] = position
    return {
        "snapshot_type": "verification_queue_triage",
        "generated_at_utc": now.isoformat().replace("+00:00", "Z"),
        "read_only": True,
        "mutation_scope": "none",
        "item_count": len(items),
        "items": items,
    }
