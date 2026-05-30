import unittest

from verification_queue_triage.adapter import DossierVerdict, QueueRow, build_queue_snapshot, triage_item


class VerificationQueueTriageTests(unittest.TestCase):
    def test_approve_ready_item_gets_low_priority(self):
        row = QueueRow.from_dict(
            {
                "queue_id": "vq-1",
                "task_id": "task-1",
                "submitted_at_utc": "2026-05-29T18:00:00Z",
                "status": "queued",
                "task_area": "verification_dossier",
                "evidence_ref": "fixture://ok",
            }
        )
        dossier = DossierVerdict.from_dict(
            {"task_id": "task-1", "verdict": "approve", "reason_codes": [], "evidence_complete": True}
        )

        item = triage_item(row, dossier)

        self.assertEqual(item["triage_verdict"], "approve_ready")
        self.assertEqual(item["priority"], "low")
        self.assertIn("DOSSIER_APPROVE", item["reason_codes"])

    def test_investigate_item_preserves_dossier_reasons(self):
        row = QueueRow.from_dict(
            {
                "queue_id": "vq-2",
                "task_id": "task-2",
                "submitted_at_utc": "2026-05-28T06:00:00Z",
                "status": "in_review",
                "task_area": "reward_evidence",
                "evidence_ref": "fixture://review",
            }
        )
        dossier = DossierVerdict.from_dict(
            {
                "task_id": "task-2",
                "verdict": "investigate",
                "reason_codes": ["criterion_mismatch"],
                "evidence_complete": True,
            }
        )

        item = triage_item(row, dossier)

        self.assertEqual(item["triage_verdict"], "investigate")
        self.assertIn("DOSSIER_REASON_CRITERION_MISMATCH", item["reason_codes"])

    def test_snapshot_sorts_blocked_and_missing_evidence_above_approve_ready(self):
        rows = [
            QueueRow.from_dict(
                {
                    "queue_id": "vq-approve",
                    "task_id": "approve",
                    "submitted_at_utc": "2026-05-29T18:00:00Z",
                    "status": "queued",
                    "task_area": "verification_dossier",
                    "evidence_ref": "fixture://ok",
                }
            ),
            QueueRow.from_dict(
                {
                    "queue_id": "vq-blocked",
                    "task_id": "blocked",
                    "submitted_at_utc": "2026-05-21T00:00:00Z",
                    "status": "blocked",
                    "task_area": "validator_reliability",
                    "evidence_ref": "fixture://blocked",
                }
            ),
            QueueRow.from_dict(
                {
                    "queue_id": "vq-missing",
                    "task_id": "missing",
                    "submitted_at_utc": "2026-05-27T00:00:00Z",
                    "status": "needs_evidence",
                    "task_area": "task_contract",
                }
            ),
        ]
        dossiers = [
            DossierVerdict.from_dict(
                {"task_id": "approve", "verdict": "approve", "reason_codes": [], "evidence_complete": True}
            ),
            DossierVerdict.from_dict(
                {
                    "task_id": "blocked",
                    "verdict": "reject",
                    "reason_codes": ["trust_blocked"],
                    "evidence_complete": True,
                }
            ),
            DossierVerdict.from_dict(
                {
                    "task_id": "missing",
                    "verdict": "investigate",
                    "reason_codes": ["missing_evidence"],
                    "evidence_complete": False,
                }
            ),
        ]

        snapshot = build_queue_snapshot(rows, dossiers)

        self.assertEqual(snapshot["items"][0]["queue_id"], "vq-blocked")
        self.assertEqual(snapshot["items"][0]["triage_verdict"], "blocked")
        self.assertEqual(snapshot["items"][1]["triage_verdict"], "missing_evidence")
        self.assertEqual(snapshot["items"][2]["triage_verdict"], "approve_ready")
        self.assertTrue(snapshot["read_only"])
        self.assertEqual(snapshot["mutation_scope"], "none")


if __name__ == "__main__":
    unittest.main()
