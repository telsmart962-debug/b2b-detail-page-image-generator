from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import workflow_clock


class WorkflowClockTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.path = self.root / "workflow-clock.json"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_clock_has_generation_and_total_deadlines(self) -> None:
        payload, created = workflow_clock.start_or_resume_clock(self.path, now=1_000.25)
        self.assertTrue(created)
        self.assertEqual(
            payload["generation_cutoff_epoch"] - payload["started_at_epoch"],
            workflow_clock.GENERATION_CUTOFF_SECONDS,
        )
        self.assertEqual(
            payload["deadline_epoch"] - payload["started_at_epoch"],
            workflow_clock.TOTAL_LIMIT_SECONDS,
        )
        self.assertAlmostEqual(
            workflow_clock.seconds_remaining(self.path, "generation", now=1_060.25),
            workflow_clock.GENERATION_CUTOFF_SECONDS - 60,
        )

    def test_active_clock_is_reused_and_expired_clock_restarts(self) -> None:
        first, created = workflow_clock.start_or_resume_clock(self.path, now=1_000)
        self.assertTrue(created)
        active, created = workflow_clock.start_or_resume_clock(self.path, now=1_100)
        self.assertFalse(created)
        self.assertEqual(active["started_at_epoch"], first["started_at_epoch"])

        restarted, created = workflow_clock.start_or_resume_clock(
            self.path,
            now=1_000 + workflow_clock.TOTAL_LIMIT_SECONDS,
        )
        self.assertTrue(created)
        self.assertEqual(restarted["started_at_epoch"], 1_000 + workflow_clock.TOTAL_LIMIT_SECONDS)

    def test_expired_or_future_clock_cannot_pass_delivery(self) -> None:
        workflow_clock.start_or_resume_clock(self.path, now=1_000)
        with self.assertRaisesRegex(RuntimeError, "deadline has expired"):
            workflow_clock.require_time_remaining(
                self.path,
                "total",
                now=1_000 + workflow_clock.TOTAL_LIMIT_SECONDS,
            )
        with self.assertRaisesRegex(ValueError, "starts in the future"):
            workflow_clock.require_time_remaining(self.path, "total", now=900)

    def test_invalid_clock_is_rejected_by_enforcement(self) -> None:
        self.path.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Invalid or missing workflow clock"):
            workflow_clock.require_time_remaining(self.path, "total", now=1_000)


if __name__ == "__main__":
    unittest.main()
