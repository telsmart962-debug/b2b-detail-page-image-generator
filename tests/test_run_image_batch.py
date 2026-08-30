from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from workflow_clock import start_or_resume_clock


SCRIPT = SCRIPTS / "run_image_batch.py"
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
            max_generation_attempts=2,
            max_download_attempts=3,
            pending_url_ttl_seconds=3600,
            base_url="https://relay.invalid/v1",
            api_key="test-secret-not-real",
            curl_path="curl",
            connect_timeout=20,
            generation_timeout=420,
            download_timeout=180,
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def make_job(
        self,
        job_id: str = "01",
        vehicle_angle: str = "front-left-three-quarter",
        camera_position: str = "eye-level-wide",
    ) -> object:
        output = self.root / f"visual-{job_id}.png"
        fingerprint = batch.make_fingerprint(
            self.prompt,
            (self.reference,),
            vehicle_angle,
            camera_position,
            self.settings.model,
            self.settings.size,
            self.settings.quality,
            self.settings.output_format,
        )
        return batch.Job(
            job_id,
            vehicle_angle,
            camera_position,
            self.prompt,
            output,
            (self.reference,),
            fingerprint,
        )

    def make_jobs(self) -> list[object]:
        return [
            self.make_job(f"{index:02d}", angle, camera)
            for index, (angle, camera) in enumerate(
                zip(batch.ANGLE_FAMILIES, batch.CAMERA_POSITIONS),
                start=1,
            )
        ]

    def make_manifest_payload(self) -> dict[str, object]:
        return {
            "jobs": [
                {
                    "id": f"{index:02d}",
                    "vehicle_angle": batch.ANGLE_FAMILIES[index - 1],
                    "camera_position": batch.CAMERA_POSITIONS[index - 1],
                    "prompt_path": self.prompt.name,
                    "output_path": f"visual-{index:02d}.png",
                    "reference_paths": [self.reference.name],
                }
                for index in range(1, 7)
            ]
        }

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

    def test_fingerprint_changes_when_vehicle_angle_changes(self) -> None:
        first = self.make_job(vehicle_angle="head-on").fingerprint
        second = self.make_job(vehicle_angle="rear-right-three-quarter").fingerprint
        self.assertNotEqual(first, second)

    def test_fingerprint_changes_when_camera_position_changes(self) -> None:
        first = self.make_job(camera_position="eye-level-wide").fingerprint
        second = self.make_job(camera_position="low-tracking").fingerprint
        self.assertNotEqual(first, second)

    def test_manifest_requires_exactly_six_jobs(self) -> None:
        payload = self.make_manifest_payload()
        manifest = self.root / "batch.json"
        jobs = batch.load_jobs(manifest, payload, self.settings)
        self.assertEqual(len(jobs), 6)
        payload["jobs"] = payload["jobs"][:-1]
        with self.assertRaisesRegex(ValueError, "exactly 6 jobs"):
            batch.load_jobs(manifest, payload, self.settings)

    def test_manifest_requires_unique_nonempty_vehicle_angles(self) -> None:
        manifest = self.root / "batch.json"
        missing = self.make_manifest_payload()
        missing["jobs"][0].pop("vehicle_angle")
        with self.assertRaisesRegex(ValueError, "vehicle_angle must be one of"):
            batch.load_jobs(manifest, missing, self.settings)

        duplicate = self.make_manifest_payload()
        duplicate["jobs"][1]["vehicle_angle"] = duplicate["jobs"][0]["vehicle_angle"].upper()
        with self.assertRaisesRegex(ValueError, "Duplicate vehicle_angle"):
            batch.load_jobs(manifest, duplicate, self.settings)

        missing_camera = self.make_manifest_payload()
        missing_camera["jobs"][0].pop("camera_position")
        with self.assertRaisesRegex(ValueError, "camera_position must be one of"):
            batch.load_jobs(manifest, missing_camera, self.settings)

        duplicate_camera = self.make_manifest_payload()
        duplicate_camera["jobs"][1]["camera_position"] = duplicate_camera["jobs"][0][
            "camera_position"
        ]
        with self.assertRaisesRegex(ValueError, "Duplicate camera_position"):
            batch.load_jobs(manifest, duplicate_camera, self.settings)

    def test_manifest_requires_unique_resolved_output_paths(self) -> None:
        manifest = self.root / "batch.json"
        payload = self.make_manifest_payload()
        payload["jobs"][1]["output_path"] = f"folder/../{payload['jobs'][0]['output_path']}"
        with self.assertRaisesRegex(ValueError, "Duplicate output_path"):
            batch.load_jobs(manifest, payload, self.settings)

        outside = self.make_manifest_payload()
        outside["jobs"][0]["output_path"] = "../outside.png"
        with self.assertRaisesRegex(ValueError, "must stay under"):
            batch.load_jobs(manifest, outside, self.settings)

    def test_shipped_manifest_uses_the_runner_angle_and_camera_schema(self) -> None:
        example_path = Path(__file__).resolve().parents[1] / "references" / "batch-manifest.example.json"
        payload = json.loads(example_path.read_text(encoding="utf-8"))
        self.assertEqual(
            {job["vehicle_angle"] for job in payload["jobs"]},
            set(batch.ANGLE_FAMILIES),
        )
        self.assertEqual(
            {job["camera_position"] for job in payload["jobs"]},
            set(batch.CAMERA_POSITIONS),
        )
        for index, job in enumerate(payload["jobs"], start=1):
            job["prompt_path"] = self.prompt.name
            job["output_path"] = f"visual-{index:02d}.png"
            job["reference_paths"] = [self.reference.name]
        loaded = batch.load_jobs(self.root / "batch.json", payload, self.settings)
        self.assertEqual(len(loaded), 6)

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
        Image.new("RGB", (1536, 1024), "green").save(job.output_path)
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
        combined = job.sidecar_path.read_text(encoding="utf-8")
        combined += (self.root / "state.json").read_text(encoding="utf-8")
        self.assertNotIn(self.settings.api_key, combined)
        sidecar = json.loads(job.sidecar_path.read_text(encoding="utf-8"))
        self.assertEqual(sidecar["vehicle_angle"], job.vehicle_angle)
        self.assertEqual(sidecar["camera_position"], job.camera_position)

    def test_retry_after_is_capped_at_thirty_seconds(self) -> None:
        headers = self.root / "headers.txt"
        headers.write_text("HTTP/2 429\nRetry-After: 3600\n", encoding="utf-8")
        self.assertEqual(batch.retry_after_seconds(headers), 30.0)

    def test_cli_defaults_and_hard_limits_match_batch_contract(self) -> None:
        clock = self.root / "workflow-clock.json"
        start_or_resume_clock(clock)
        with mock.patch.object(
            sys,
            "argv",
            [
                "run_image_batch.py",
                "--manifest",
                "batch.json",
                "--workflow-clock",
                str(clock),
            ],
        ):
            args = batch.parse_args()
        self.assertEqual(args.concurrency, 2)
        self.assertEqual(args.time_budget_minutes, 24.0)
        self.assertEqual(batch.MAX_CONCURRENCY, 3)
        self.assertEqual(batch.MAX_TIME_BUDGET_MINUTES, 24.0)
        self.assertEqual(batch.MAX_DOWNLOAD_TIMEOUT_SECONDS, 90)

        manifest = self.root / "batch.json"
        manifest.write_text(
            json.dumps({"base_url": "https://relay.invalid/v1", "jobs": []}),
            encoding="utf-8",
        )
        with mock.patch.object(
            sys,
            "argv",
            [
                "run_image_batch.py",
                "--manifest",
                str(manifest),
                "--workflow-clock",
                str(clock),
                "--dry-run",
                "--time-budget-minutes",
                "24.1",
            ],
        ):
            with self.assertRaisesRegex(SystemExit, "no greater than 24"):
                batch.main()

    def test_generation_timeout_is_hard_truncated_by_remaining_budget(self) -> None:
        job = self.make_job()
        state = batch.StateStore(self.root / "state.json", "manifest")
        captured: dict[str, object] = {}

        def fake_run_process(args, stdin_text, timeout, api_key):
            captured["timeout"] = timeout
            captured["max_time"] = float(args[args.index("--max-time") + 1])
            captured["prompt"] = next(
                value for value in args if value.startswith("prompt=")
            )
            Path(args[args.index("--output") + 1]).write_text(
                json.dumps({"error": {"message": "bad request"}}), encoding="utf-8"
            )
            Path(args[args.index("--dump-header") + 1]).write_text("", encoding="utf-8")
            return subprocess.CompletedProcess(args, 0, stdout="400", stderr="")

        with mock.patch.object(batch, "run_process", side_effect=fake_run_process):
            result = batch.submit_generation_attempt(
                job,
                self.settings,
                state,
                time.monotonic() + 2.0,
                attempt=1,
            )
        self.assertFalse(result.success)
        self.assertLessEqual(float(captured["timeout"]), 2.0)
        self.assertLessEqual(float(captured["max_time"]), 2.0)
        self.assertIn("Broad product-facing angle: front left three quarter", captured["prompt"])
        self.assertIn("Camera position and grammar: eye level wide", captured["prompt"])
        self.assertIn("Prohibited broad angles", captured["prompt"])

    def test_first_attempts_are_fair_and_each_job_stops_after_two_attempts(self) -> None:
        jobs = self.make_jobs()
        state = batch.StateStore(self.root / "state.json", "manifest")
        calls: list[tuple[str, int]] = []
        calls_lock = threading.Lock()

        def fake_attempt(job, settings, state_store, deadline, attempt):
            with calls_lock:
                calls.append((job.job_id, attempt))
            if job.job_id in {"01", "02"} and attempt == 1:
                return batch.GenerationAttemptResult(False, "transient", True, 0.0)
            job.output_path.write_bytes(f"image-{job.job_id}".encode("ascii"))
            return batch.GenerationAttemptResult(True, "generated")

        with mock.patch.object(batch, "submit_generation_attempt", side_effect=fake_attempt):
            results = batch.run_generation_queue(
                jobs,
                self.settings,
                state,
                time.monotonic() + 30,
                concurrency=2,
            )

        self.assertEqual(sum(1 for _, success, _ in results if success), 6)
        first_retry = min(index for index, (_, attempt) in enumerate(calls) if attempt == 2)
        first_pass_ids = {job_id for job_id, attempt in calls[:first_retry] if attempt == 1}
        self.assertEqual(first_pass_ids, {f"{index:02d}" for index in range(1, 7)})
        self.assertTrue(all(attempt <= 2 for _, attempt in calls))

    def test_expired_pending_download_is_cleared_and_generation_can_continue(self) -> None:
        job = self.make_job()
        batch.atomic_json(
            job.pending_path,
            {
                "fingerprint": job.fingerprint,
                "url": "https://example.invalid/expired",
                "created_at": batch.utc_now(),
            },
        )
        state = batch.StateStore(self.root / "state.json", "manifest")
        expired = batch.DownloadResult(False, "download URL unavailable: HTTP 403", expired=True)

        def fake_run_process(args, stdin_text, timeout, api_key):
            Path(args[args.index("--output") + 1]).write_text(
                json.dumps({"error": {"message": "fresh request reached provider"}}),
                encoding="utf-8",
            )
            Path(args[args.index("--dump-header") + 1]).write_text("", encoding="utf-8")
            return subprocess.CompletedProcess(args, 0, stdout="400", stderr="")

        with mock.patch.object(batch, "download_url", return_value=expired), mock.patch.object(
            batch, "run_process", side_effect=fake_run_process
        ) as process:
            result = batch.submit_generation_attempt(
                job, self.settings, state, time.monotonic() + 30, attempt=1
            )
        self.assertFalse(result.success)
        self.assertFalse(job.pending_path.exists())
        self.assertEqual(process.call_count, 1)

    def test_valid_pending_url_download_skips_paid_generation_request(self) -> None:
        job = self.make_job()
        batch.atomic_json(
            job.pending_path,
            {
                "fingerprint": job.fingerprint,
                "url": "https://example.invalid/still-valid",
                "created_at": batch.utc_now(),
            },
        )
        state = batch.StateStore(self.root / "state.json", "manifest")
        with mock.patch.object(
            batch,
            "download_url",
            return_value=batch.DownloadResult(True, "downloaded"),
        ) as download, mock.patch.object(batch, "run_process") as generation:
            result = batch.submit_generation_attempt(
                job, self.settings, state, time.monotonic() + 30, attempt=1
            )
        self.assertTrue(result.success)
        self.assertEqual(download.call_count, 1)
        generation.assert_not_called()

    def test_pending_url_older_than_ttl_is_removed_without_download(self) -> None:
        job = self.make_job()
        old = (
            batch.dt.datetime.now(batch.dt.timezone.utc) - batch.dt.timedelta(hours=2)
        ).isoformat(timespec="seconds")
        batch.atomic_json(
            job.pending_path,
            {
                "fingerprint": job.fingerprint,
                "url": "https://example.invalid/expired",
                "created_at": old,
            },
        )
        state = batch.StateStore(self.root / "state.json", "manifest")
        with mock.patch.object(batch, "download_url") as download:
            result = batch.resume_pending_download(
                job, self.settings, state, time.monotonic() + 30
            )
        self.assertIsNone(result)
        download.assert_not_called()
        self.assertFalse(job.pending_path.exists())

    def test_download_classifies_expired_http_statuses_without_retries(self) -> None:
        job = self.make_job()
        state = batch.StateStore(self.root / "state.json", "manifest")
        for status in (401, 403, 404, 410):
            with self.subTest(status=status):
                completed = subprocess.CompletedProcess([], 0, stdout=str(status), stderr="")
                with mock.patch.object(batch, "run_process", return_value=completed) as process:
                    result = batch.download_url(
                        job,
                        "https://example.invalid/image",
                        self.settings,
                        state,
                        time.monotonic() + 30,
                    )
                self.assertTrue(result.expired)
                self.assertEqual(process.call_count, 1)

    def test_download_retries_use_their_own_bounded_attempt_budget(self) -> None:
        job = self.make_job()
        state = batch.StateStore(self.root / "state.json", "manifest")
        with mock.patch.object(
            batch,
            "run_process",
            side_effect=RuntimeError("temporary transport failure"),
        ) as process:
            result = batch.download_url(
                job,
                "https://example.invalid/image",
                self.settings,
                state,
                time.monotonic() + 30,
            )
        self.assertFalse(result.success)
        self.assertEqual(process.call_count, self.settings.max_download_attempts)

    def test_resume_reuses_successes_and_generates_only_missing_jobs(self) -> None:
        jobs = self.make_jobs()
        for job in jobs[:4]:
            part = job.output_path.with_suffix(".png.part")
            Image.new("RGB", (1536, 1024), "green").save(part, format="PNG")
            batch.finalize_output(job, part, self.settings)
        original_hashes = {job.job_id: batch.sha256_file(job.output_path) for job in jobs[:4]}
        state = batch.StateStore(self.root / "state.json", "manifest")
        generation_jobs = []
        for job in jobs:
            prepared = batch.prepare_job(
                job, self.settings, state, time.monotonic() + 30, rerun=False
            )
            if prepared is None:
                generation_jobs.append(job)
        self.assertEqual([job.job_id for job in generation_jobs], ["05", "06"])

        generated_ids: list[str] = []

        def fake_attempt(job, settings, state_store, deadline, attempt):
            generated_ids.append(job.job_id)
            job.output_path.write_bytes(f"image-{job.job_id}".encode("ascii"))
            return batch.GenerationAttemptResult(True, "generated")

        with mock.patch.object(batch, "submit_generation_attempt", side_effect=fake_attempt):
            results = batch.run_generation_queue(
                generation_jobs,
                self.settings,
                state,
                time.monotonic() + 30,
                concurrency=2,
            )
        self.assertEqual(set(generated_ids), {"05", "06"})
        self.assertEqual(sum(1 for _, success, _ in results if success), 2)
        self.assertEqual(
            {job.job_id: batch.sha256_file(job.output_path) for job in jobs[:4]},
            original_hashes,
        )

    def test_generation_queue_rejects_concurrency_above_three(self) -> None:
        state = batch.StateStore(self.root / "state.json", "manifest")
        with self.assertRaisesRegex(ValueError, "between 1 and 3"):
            batch.run_generation_queue(
                self.make_jobs(),
                self.settings,
                state,
                time.monotonic() + 30,
                concurrency=4,
            )


if __name__ == "__main__":
    unittest.main()
