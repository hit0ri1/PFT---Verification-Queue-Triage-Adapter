"""CLI for emitting one sorted verification queue snapshot from local fixtures."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .adapter import DossierVerdict, QueueRow, build_queue_snapshot


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_queue_rows(path: Path) -> list[QueueRow]:
    payload = load_json(path)
    rows = payload.get("queue_rows", payload) if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError(f"{path} must contain a JSON list or a queue_rows list")
    return [QueueRow.from_dict(row) for row in rows]


def load_dossier_verdicts(path: Path) -> list[DossierVerdict]:
    payload = load_json(path)
    verdicts = payload.get("dossier_verdicts", payload) if isinstance(payload, dict) else payload
    if not isinstance(verdicts, list):
        raise ValueError(f"{path} must contain a JSON list or a dossier_verdicts list")
    return [DossierVerdict.from_dict(verdict) for verdict in verdicts]


def main() -> int:
    parser = argparse.ArgumentParser(description="Emit a read-only verification queue triage snapshot.")
    parser.add_argument("--queue", type=Path, default=Path("fixtures/verification_queue_rows.json"))
    parser.add_argument("--dossiers", type=Path, default=Path("fixtures/precomputed_dossier_verdicts.json"))
    parser.add_argument("--out", type=Path, help="Optional path to write the same JSON snapshot.")
    args = parser.parse_args()

    snapshot = build_queue_snapshot(load_queue_rows(args.queue), load_dossier_verdicts(args.dossiers))
    rendered = json.dumps(snapshot, indent=2, sort_keys=True) + "\n"

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")

    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
