from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

from PIL import Image


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_image_batch.py"
SPEC = importlib.util.spec_from_file_location("run_image_batch", SCRIPT)
assert SPEC and SPEC.loader
batch = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = batch
SPEC.loader.exec_module(batch)


class BatchRunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.prompt = self.root / "prompt.txt"
        self.prompt.write_text("A premium product scene", encoding="utf-8")
        self.reference = self.root / "reference.png"
        Image.new("RGB", (64, 64), "blue").save(self.reference)
        self.output = self.root / "visual.png"
        self.settings = batch.Settings(
            model="gpt-image-2",
            size="1536x1024",
            quality="high",
            output_format="png",
            max_retries=3,
            base_url="https://relay.invalid/v1",
            api_key="test-secret-not-real",
            curl_path="curl",
            connect_timeout=20,
            generation_timeout=420,
            download_timeout=180,
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def make_job(self) -> object:
        fingerprint = batch.make_fingerprint(
            self.prompt,
            (self.reference,),
            self.settings.model,
            self.settings.size,
            self.settings.quality,
            self.settings.output_format,
        )
        return batch.Job("01", self.prompt, self.output, (self.reference,), fingerprint)

    def test_validate_image_rejects_wrong_dimensions(self) -> None:
        Image.new("RGB", (512, 512), "red").save(self.output)
        valid, reason = batch.validate_image(self.output, "1536x1024")
        self.assertFalse(valid)
        self.assertIn("expected 1536x1024", reason or "")

    def test_fingerprint_changes_when_prompt_changes(self) -> None:
        first = self.make_job().fingerprint
        self.prompt.write_text("A different scene", encoding="utf-8")
        second = self.make_job().fingerprint
        self.assertNotEqual(first, second)

    def test_successful_output_is_reused_without_network(self) -> None:
        job = self.make_job()
        part = self.root / "visual.png.part"
        Image.new("RGB", (1536, 1024), "green").save(part, format="PNG")
        batch.finalize_output(job, part, self.settings)
        state = batch.StateStore(self.root / "state.json", "manifest")
        job_id, success, message = batch.run_job(
            job, self.settings, state, time.monotonic() + 30, rerun=False
        )
        self.assertEqual(job_id, "01")
        self.assertTrue(success)
        self.assertEqual(message, "reused")
        self.assertEqual(state.get("01")["status"], "succeeded")

    def test_output_without_matching_sidecar_is_stale(self) -> None:
        job = self.make_job()
        Image.new("RGB", (1536, 1024), "green").save(self.output)
        state = batch.StateStore(self.root / "state.json", "manifest")
        _, success, message = batch.run_job(
            job, self.settings, state, time.monotonic() + 30, rerun=False
        )
        self.assertFalse(success)
        self.assertIn("stale output", message)
        self.assertEqual(state.get("01")["status"], "stale")

    def test_active_lock_blocks_second_runner(self) -> None:
        lock_path = self.root / "batch.lock"
        with batch.BatchLock(lock_path):
            with self.assertRaises(RuntimeError):
                with batch.BatchLock(lock_path):
                    pass
        self.assertFalse(lock_path.exists())

    def test_state_and_sidecar_do_not_contain_api_key(self) -> None:
        job = self.make_job()
        part = self.root / "visual.png.part"
        Image.new("RGB", (1536, 1024), "green").save(part, format="PNG")
        batch.finalize_output(job, part, self.settings)
        state = batch.StateStore(self.root / "state.json", "manifest")
        state.update("01", status="succeeded", message="done")
        combined = self.output.with_suffix(".png.image2.json").read_text(encoding="utf-8")
        combined += (self.root / "state.json").read_text(encoding="utf-8")
        self.assertNotIn(self.settings.api_key, combined)


if __name__ == "__main__":
    unittest.main()
