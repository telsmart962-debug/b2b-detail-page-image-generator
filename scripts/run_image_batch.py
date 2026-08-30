#!/usr/bin/env python3
"""Run a resumable, bounded-concurrency gpt-image-2 relay batch."""

from __future__ import annotations

import argparse
import base64
import collections
import concurrent.futures
import datetime as dt
import hashlib
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from workflow_clock import require_time_remaining

try:
    from PIL import Image
except ImportError as exc:
    raise SystemExit("Pillow is required. Install it in the active Python environment.") from exc


RETRYABLE_HTTP = {408, 409, 425, 429, 500, 502, 503, 504}
EXPIRED_DOWNLOAD_HTTP = {401, 403, 404, 410}
DEFAULT_SIZE = "1536x1024"
DEFAULT_MODEL = "gpt-image-2"
DEFAULT_QUALITY = "high"
DEFAULT_FORMAT = "png"
REQUIRED_JOB_COUNT = 6
MAX_CONCURRENCY = 3
MAX_TIME_BUDGET_MINUTES = 24.0
MAX_GENERATION_ATTEMPTS = 2
MAX_RETRY_AFTER_SECONDS = 30.0
DEFAULT_DOWNLOAD_ATTEMPTS = 3
DEFAULT_PENDING_URL_TTL_SECONDS = 3600
MAX_DOWNLOAD_TIMEOUT_SECONDS = 90
ANGLE_FAMILIES = (
    "front-left-three-quarter",
    "true-right-side",
    "head-on",
    "rear-right-three-quarter",
    "true-rear",
    "rear-left-three-quarter",
)
CAMERA_POSITIONS = (
    "eye-level-wide",
    "low-tracking",
    "low-symmetric",
    "elevated-documentary",
    "telephoto-compression",
    "low-wide-environmental",
)


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_size(value: str) -> tuple[int, int]:
    try:
        width_text, height_text = value.lower().split("x", 1)
        return int(width_text), int(height_text)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid image size: {value}") from exc


def validate_image(path: Path, size: str) -> tuple[bool, str | None]:
    if not path.is_file() or path.stat().st_size < 1024:
        return False, "missing or too small"
    expected = parse_size(size)
    try:
        with Image.open(path) as image:
            actual = image.size
            image.verify()
    except Exception as exc:  # noqa: BLE001
        return False, f"cannot decode: {exc}"
    if actual != expected:
        return False, f"expected {expected[0]}x{expected[1]}, got {actual[0]}x{actual[1]}"
    return True, None


def read_env_file(path: Path | None) -> dict[str, str]:
    values: dict[str, str] = {}
    if path is None or not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def resolve_path(manifest_dir: Path, value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = manifest_dir / path
    return path.resolve()


def safe_id(value: str) -> str:
    if not value or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for char in value):
        raise ValueError(f"Invalid job id: {value!r}")
    return value


def mime_for(path: Path) -> str:
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed if guessed and guessed.startswith("image/") else "application/octet-stream"


def sanitize(message: str, secret: str) -> str:
    clean = message.replace(secret, "[REDACTED]") if secret else message
    return " ".join(clean.split())[:800]


def pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        process_query_limited_information = 0x1000
        still_active = 259
        handle = ctypes.windll.kernel32.OpenProcess(
            process_query_limited_information, False, pid
        )
        if not handle:
            return False
        try:
            exit_code = ctypes.c_ulong()
            if not ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return False
            return exit_code.value == still_active
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


class BatchLock:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.acquired = False

    def __enter__(self) -> "BatchLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                old = json.loads(self.path.read_text(encoding="utf-8"))
                old_pid = int(old.get("pid", 0))
            except (OSError, ValueError, json.JSONDecodeError):
                old_pid = 0
            if pid_running(old_pid):
                raise RuntimeError(f"Another batch runner is active with PID {old_pid}")
            self.path.unlink(missing_ok=True)
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        descriptor = os.open(self.path, flags)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump({"pid": os.getpid(), "started_at": utc_now()}, handle)
        self.acquired = True
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if self.acquired:
            self.path.unlink(missing_ok=True)


class StateStore:
    def __init__(self, path: Path, manifest_sha256: str) -> None:
        self.path = path
        self.lock = threading.Lock()
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            loaded = {}
        self.data: dict[str, Any] = {
            "schema_version": 1,
            "manifest_sha256": manifest_sha256,
            "updated_at": utc_now(),
            "jobs": loaded.get("jobs", {}),
        }
        self._write()

    def _write(self) -> None:
        self.data["updated_at"] = utc_now()
        atomic_json(self.path, self.data)

    def get(self, job_id: str) -> dict[str, Any]:
        with self.lock:
            return dict(self.data["jobs"].get(job_id, {}))

    def update(self, job_id: str, **fields: Any) -> None:
        with self.lock:
            current = dict(self.data["jobs"].get(job_id, {}))
            current.update(fields)
            current["updated_at"] = utc_now()
            self.data["jobs"][job_id] = current
            self._write()


@dataclass(frozen=True)
class Job:
    job_id: str
    vehicle_angle: str
    camera_position: str
    prompt_path: Path
    output_path: Path
    reference_paths: tuple[Path, ...]
    fingerprint: str

    @property
    def sidecar_path(self) -> Path:
        return self.output_path.with_suffix(self.output_path.suffix + ".image2.json")

    @property
    def pending_path(self) -> Path:
        return self.output_path.with_suffix(self.output_path.suffix + ".pending.json")


@dataclass(frozen=True)
class Settings:
    model: str
    size: str
    quality: str
    output_format: str
    max_generation_attempts: int
    max_download_attempts: int
    pending_url_ttl_seconds: int
    base_url: str
    api_key: str
    curl_path: str
    connect_timeout: int
    generation_timeout: int
    download_timeout: int


@dataclass(frozen=True)
class DownloadResult:
    success: bool
    message: str
    expired: bool = False


@dataclass(frozen=True)
class GenerationAttemptResult:
    success: bool
    message: str
    retryable: bool = False
    retry_after: float = 0.0


@dataclass(frozen=True)
class ScheduledAttempt:
    job: Job
    attempt: int
    eligible_at: float


def make_fingerprint(
    prompt_path: Path,
    reference_paths: tuple[Path, ...],
    vehicle_angle: str,
    camera_position: str,
    model: str,
    size: str,
    quality: str,
    output_format: str,
) -> str:
    digest = hashlib.sha256()
    for value in (model, size, quality, output_format):
        digest.update(value.encode("utf-8"))
        digest.update(b"\0")
    digest.update(" ".join(vehicle_angle.split()).casefold().encode("utf-8"))
    digest.update(b"\0")
    digest.update(" ".join(camera_position.split()).casefold().encode("utf-8"))
    digest.update(b"\0")
    digest.update(prompt_path.read_bytes())
    for reference in reference_paths:
        digest.update(str(reference).encode("utf-8"))
        digest.update(b"\0")
        digest.update(bytes.fromhex(sha256_file(reference)))
    return digest.hexdigest()


def load_jobs(manifest_path: Path, payload: dict[str, Any], settings: Settings) -> list[Job]:
    manifest_dir = manifest_path.parent
    raw_jobs = payload.get("jobs")
    if not isinstance(raw_jobs, list) or len(raw_jobs) != REQUIRED_JOB_COUNT:
        raise ValueError(f"Manifest must contain exactly {REQUIRED_JOB_COUNT} jobs")
    jobs: list[Job] = []
    seen_ids: set[str] = set()
    seen_angles: set[str] = set()
    seen_cameras: set[str] = set()
    seen_outputs: set[Path] = set()
    for raw in raw_jobs:
        job_id = safe_id(str(raw.get("id", "")))
        if job_id in seen_ids:
            raise ValueError(f"Duplicate job id: {job_id}")
        seen_ids.add(job_id)
        vehicle_angle = str(raw.get("vehicle_angle", "")).strip().casefold()
        if vehicle_angle not in ANGLE_FAMILIES:
            raise ValueError(
                f"Job {job_id} vehicle_angle must be one of: {', '.join(ANGLE_FAMILIES)}"
            )
        if vehicle_angle in seen_angles:
            raise ValueError(f"Duplicate vehicle_angle: {vehicle_angle}")
        seen_angles.add(vehicle_angle)
        camera_position = str(raw.get("camera_position", "")).strip().casefold()
        if camera_position not in CAMERA_POSITIONS:
            raise ValueError(
                f"Job {job_id} camera_position must be one of: {', '.join(CAMERA_POSITIONS)}"
            )
        if camera_position in seen_cameras:
            raise ValueError(f"Duplicate camera_position: {camera_position}")
        seen_cameras.add(camera_position)
        prompt_path = resolve_path(manifest_dir, str(raw["prompt_path"]))
        output_path = resolve_path(manifest_dir, str(raw["output_path"]))
        try:
            output_path.relative_to(manifest_dir)
        except ValueError as exc:
            raise ValueError(
                f"Job {job_id} output_path must stay under the manifest work directory"
            ) from exc
        if output_path in seen_outputs:
            raise ValueError(f"Duplicate output_path: {output_path}")
        seen_outputs.add(output_path)
        references = tuple(resolve_path(manifest_dir, str(item)) for item in raw.get("reference_paths", []))
        if not prompt_path.is_file():
            raise FileNotFoundError(f"Prompt not found for {job_id}: {prompt_path}")
        if not references:
            raise ValueError(f"Job {job_id} has no identity references")
        for reference in references:
            if not reference.is_file():
                raise FileNotFoundError(f"Reference not found for {job_id}: {reference}")
        fingerprint = make_fingerprint(
            prompt_path,
            references,
            vehicle_angle,
            camera_position,
            settings.model,
            settings.size,
            settings.quality,
            settings.output_format,
        )
        jobs.append(
            Job(
                job_id,
                vehicle_angle,
                camera_position,
                prompt_path,
                output_path,
                references,
                fingerprint,
            )
        )
    return jobs


def build_generation_prompt(job: Job) -> str:
    base_prompt = job.prompt_path.read_text(encoding="utf-8-sig").rstrip()
    prohibited = ", ".join(
        angle.replace("-", " ") for angle in ANGLE_FAMILIES if angle != job.vehicle_angle
    )
    return (
        f"{base_prompt}\n\n"
        "NON-NEGOTIABLE SHOT ASSIGNMENT FOR THIS PAGE:\n"
        f"- Broad product-facing angle: {job.vehicle_angle.replace('-', ' ')}.\n"
        f"- Camera position and grammar: {job.camera_position.replace('-', ' ')}.\n"
        f"- Prohibited broad angles for this page: {prohibited}.\n"
        "Treat this assignment as an identity-preserving composition constraint, not a suggestion. "
        "Do not substitute a convenient front three-quarter view."
    )


def read_sidecar(job: Job) -> dict[str, Any]:
    try:
        return json.loads(job.sidecar_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def output_matches(job: Job, settings: Settings) -> tuple[bool, str | None]:
    valid, error = validate_image(job.output_path, settings.size)
    if not valid:
        return False, error
    sidecar = read_sidecar(job)
    if sidecar.get("fingerprint") != job.fingerprint:
        return False, "missing or mismatched generation fingerprint"
    if sidecar.get("sha256") != sha256_file(job.output_path):
        return False, "output checksum does not match sidecar"
    return True, None


def archive_existing(job: Job) -> None:
    if not job.output_path.exists() and not job.sidecar_path.exists():
        return
    archive = job.output_path.parent / "rejected"
    archive.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    if job.output_path.exists():
        os.replace(job.output_path, archive / f"{job.output_path.stem}-{stamp}{job.output_path.suffix}")
    if job.sidecar_path.exists():
        os.replace(job.sidecar_path, archive / f"{job.output_path.stem}-{stamp}.image2.json")


def retry_after_seconds(headers_path: Path) -> float | None:
    try:
        lines = headers_path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        if line.lower().startswith("retry-after:"):
            value = line.split(":", 1)[1].strip()
            try:
                return min(MAX_RETRY_AFTER_SECONDS, max(0.0, float(value)))
            except ValueError:
                return None
    return None


def curl_auth_config(api_key: str) -> str:
    if any(char in api_key for char in ('"', "\r", "\n")):
        raise ValueError("API key contains unsupported characters")
    return f'header = "Authorization: Bearer {api_key}"\n'


def run_process(
    args: list[str],
    stdin_text: str,
    timeout: float,
    api_key: str,
) -> subprocess.CompletedProcess[str]:
    if timeout <= 0:
        raise RuntimeError("curl process skipped because the time budget is exhausted")
    try:
        return subprocess.run(
            args,
            input=stdin_text,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"curl process timeout after {timeout:.0f}s") from exc
    except OSError as exc:
        raise RuntimeError(sanitize(f"cannot start curl: {exc}", api_key)) from exc


def remaining(deadline: float) -> float:
    return deadline - time.monotonic()


def parse_http_status(value: str) -> int:
    text = value.strip()
    return int(text[-3:]) if len(text) >= 3 and text[-3:].isdigit() else 0


def download_url(
    job: Job,
    url: str,
    settings: Settings,
    state: StateStore,
    deadline: float,
) -> DownloadResult:
    part_path = job.output_path.with_suffix(job.output_path.suffix + ".part")
    error = "download failed"
    for attempt in range(1, settings.max_download_attempts + 1):
        attempt_timeout = min(float(settings.download_timeout), max(0.0, remaining(deadline)))
        if attempt_timeout <= 0:
            return DownloadResult(False, "time budget exhausted during download")
        state.update(job.job_id, status="download_pending", download_attempt=attempt)
        part_path.unlink(missing_ok=True)
        config = f'url = "{url.replace(chr(34), "%22")}"\n'
        args = [
            settings.curl_path,
            "--config",
            "-",
            "-sS",
            "-L",
            "--connect-timeout",
            str(min(float(settings.connect_timeout), attempt_timeout)),
            "--max-time",
            str(attempt_timeout),
            "--output",
            str(part_path),
            "--write-out",
            "%{http_code}",
        ]
        try:
            result = run_process(args, config, attempt_timeout, settings.api_key)
        except RuntimeError as exc:
            result = None
            error = sanitize(str(exc), settings.api_key)
            status = 0
        else:
            error = sanitize(result.stderr, settings.api_key)
            status = parse_http_status(result.stdout)
        if status in EXPIRED_DOWNLOAD_HTTP:
            part_path.unlink(missing_ok=True)
            return DownloadResult(False, f"download URL unavailable: HTTP {status}", expired=True)
        if result is not None and result.returncode == 0 and 200 <= status < 300:
            valid, validation_error = validate_image(part_path, settings.size)
            if valid:
                finalize_output(job, part_path, settings)
                job.pending_path.unlink(missing_ok=True)
                return DownloadResult(True, "downloaded")
            error = f"downloaded image invalid: {validation_error}"
        elif result is not None and result.returncode == 0 and status not in RETRYABLE_HTTP:
            error = f"non-retryable download failure: HTTP {status}: {error or 'download failed'}"
            break
    part_path.unlink(missing_ok=True)
    return DownloadResult(False, error or "download failed")


def finalize_output(job: Job, part_path: Path, settings: Settings) -> None:
    job.output_path.parent.mkdir(parents=True, exist_ok=True)
    checksum = sha256_file(part_path)
    sidecar = {
        "schema_version": 1,
        "job_id": job.job_id,
        "vehicle_angle": job.vehicle_angle,
        "camera_position": job.camera_position,
        "fingerprint": job.fingerprint,
        "sha256": checksum,
        "model": settings.model,
        "size": settings.size,
        "quality": settings.quality,
        "output_format": settings.output_format,
        "completed_at": utc_now(),
    }
    atomic_json(job.sidecar_path, sidecar)
    os.replace(part_path, job.output_path)


def pending_url_expired(pending: dict[str, Any], ttl_seconds: int) -> bool:
    created_at = pending.get("created_at")
    if not created_at:
        return False
    try:
        created = dt.datetime.fromisoformat(str(created_at))
    except ValueError:
        return True
    if created.tzinfo is None:
        created = created.replace(tzinfo=dt.timezone.utc)
    age = (dt.datetime.now(dt.timezone.utc) - created.astimezone(dt.timezone.utc)).total_seconds()
    return age >= ttl_seconds


def resume_pending_download(
    job: Job,
    settings: Settings,
    state: StateStore,
    deadline: float,
) -> DownloadResult | None:
    try:
        pending = json.loads(job.pending_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None
    if pending.get("fingerprint") != job.fingerprint or not pending.get("url"):
        job.pending_path.unlink(missing_ok=True)
        return None
    if pending_url_expired(pending, settings.pending_url_ttl_seconds):
        job.pending_path.unlink(missing_ok=True)
        state.update(job.job_id, status="pending_url_expired", message="saved download URL expired")
        return None
    result = download_url(job, str(pending["url"]), settings, state, deadline)
    if result.expired:
        job.pending_path.unlink(missing_ok=True)
        state.update(job.job_id, status="pending_url_expired", message=result.message)
        return None
    return result


def submit_generation_attempt(
    job: Job,
    settings: Settings,
    state: StateStore,
    deadline: float,
    attempt: int,
) -> GenerationAttemptResult:
    if attempt == 1:
        pending_result = resume_pending_download(job, settings, state, deadline)
        if pending_result is not None:
            if pending_result.success:
                return GenerationAttemptResult(True, pending_result.message)
            return GenerationAttemptResult(False, pending_result.message)
    prompt = build_generation_prompt(job)
    auth_config = curl_auth_config(settings.api_key)
    attempt_timeout = min(float(settings.generation_timeout), max(0.0, remaining(deadline)))
    if attempt_timeout <= 0:
        return GenerationAttemptResult(False, "time budget exhausted before generation request")
    state.update(job.job_id, status="running", generation_attempt=attempt)
    job.output_path.parent.mkdir(parents=True, exist_ok=True)
    response_fd, response_name = tempfile.mkstemp(
        prefix=f".{job.job_id}-", suffix=".response.json", dir=job.output_path.parent
    )
    os.close(response_fd)
    headers_fd, headers_name = tempfile.mkstemp(
        prefix=f".{job.job_id}-", suffix=".headers.txt", dir=job.output_path.parent
    )
    os.close(headers_fd)
    response_path = Path(response_name)
    headers_path = Path(headers_name)
    args = [
        settings.curl_path,
        "--config",
        "-",
        "-sS",
        "-X",
        "POST",
        f"{settings.base_url}/images/edits",
        "--connect-timeout",
        str(min(float(settings.connect_timeout), attempt_timeout)),
        "--max-time",
        str(attempt_timeout),
        "--output",
        str(response_path),
        "--dump-header",
        str(headers_path),
        "--write-out",
        "%{http_code}",
        "--form-string",
        f"model={settings.model}",
        "--form-string",
        f"prompt={prompt}",
        "--form-string",
        f"size={settings.size}",
        "--form-string",
        f"quality={settings.quality}",
        "--form-string",
        f"output_format={settings.output_format}",
    ]
    for reference in job.reference_paths:
        args.extend(["--form", f"image[]=@{reference};type={mime_for(reference)}"])
    try:
        result = run_process(args, auth_config, attempt_timeout, settings.api_key)
        status = parse_http_status(result.stdout)
        stderr = sanitize(result.stderr, settings.api_key)
    except RuntimeError as exc:
        result = None
        status = 0
        stderr = sanitize(str(exc), settings.api_key)
    try:
        body = json.loads(response_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        body = {}
    retry_after = retry_after_seconds(headers_path)
    response_path.unlink(missing_ok=True)
    headers_path.unlink(missing_ok=True)

    if result is not None and result.returncode == 0 and 200 <= status < 300:
        data = body.get("data") or []
        item = data[0] if data else {}
        if item.get("url"):
            atomic_json(
                job.pending_path,
                {"fingerprint": job.fingerprint, "url": item["url"], "created_at": utc_now()},
            )
            state.update(job.job_id, status="download_pending")
            download = download_url(job, str(item["url"]), settings, state, deadline)
            if download.success:
                return GenerationAttemptResult(True, download.message)
            if download.expired:
                job.pending_path.unlink(missing_ok=True)
                return GenerationAttemptResult(
                    False,
                    download.message,
                    retryable=True,
                    retry_after=retry_after or 0.0,
                )
            return GenerationAttemptResult(False, download.message)
        if item.get("b64_json"):
            part_path = job.output_path.with_suffix(job.output_path.suffix + ".part")
            try:
                part_path.write_bytes(base64.b64decode(item["b64_json"], validate=True))
            except (ValueError, OSError) as exc:
                error = f"invalid base64 image response: {exc}"
            else:
                valid, validation_error = validate_image(part_path, settings.size)
                if valid:
                    finalize_output(job, part_path, settings)
                    return GenerationAttemptResult(True, "decoded")
                error = f"decoded image invalid: {validation_error}"
            part_path.unlink(missing_ok=True)
        else:
            error = "successful response contained neither url nor b64_json"
        return GenerationAttemptResult(
            False,
            error,
            retryable=True,
            retry_after=retry_after or 0.0,
        )

    api_message = str((body.get("error") or {}).get("message", ""))
    error = sanitize(api_message or stderr or f"HTTP {status}", settings.api_key)
    retryable = result is None or result.returncode != 0 or status == 0 or status in RETRYABLE_HTTP
    if retryable:
        delay = retry_after if retry_after is not None else min(
            MAX_RETRY_AFTER_SECONDS, 5.0 * (2 ** (attempt - 1))
        )
        return GenerationAttemptResult(False, error or "generation failed", True, delay)
    return GenerationAttemptResult(
        False,
        f"non-retryable request failure: HTTP {status}: {error}",
    )


def mark_job_succeeded(
    job: Job,
    state: StateStore,
    message: str,
    *,
    reused: bool = False,
) -> tuple[str, bool, str]:
    state.update(
        job.job_id,
        status="succeeded",
        fingerprint=job.fingerprint,
        output=str(job.output_path),
        sha256=sha256_file(job.output_path),
        reused=reused,
        message=message,
    )
    return job.job_id, True, message


def prepare_job(
    job: Job,
    settings: Settings,
    state: StateStore,
    deadline: float,
    rerun: bool,
) -> tuple[str, bool, str] | None:
    if rerun:
        archive_existing(job)
        job.pending_path.unlink(missing_ok=True)
    else:
        matched, reason = output_matches(job, settings)
        if matched:
            state.update(
                job.job_id,
                status="succeeded",
                fingerprint=job.fingerprint,
                output=str(job.output_path),
                reused=True,
            )
            return job.job_id, True, "reused"
        if job.output_path.exists():
            state.update(
                job.job_id,
                status="stale",
                fingerprint=job.fingerprint,
                output=str(job.output_path),
                message=reason,
            )
            return job.job_id, False, f"stale output: {reason}; use --rerun {job.job_id}"

    state.update(
        job.job_id,
        status="pending",
        fingerprint=job.fingerprint,
        output=str(job.output_path),
        reused=False,
        message=None,
    )
    return None


def run_job(
    job: Job,
    settings: Settings,
    state: StateStore,
    deadline: float,
    rerun: bool,
) -> tuple[str, bool, str]:
    """Compatibility helper for one job; batch retries are scheduled centrally."""
    prepared = prepare_job(job, settings, state, deadline, rerun)
    if prepared is not None:
        return prepared
    outcome = submit_generation_attempt(job, settings, state, deadline, attempt=1)
    if outcome.success:
        return mark_job_succeeded(job, state, outcome.message)
    status = "budget_exhausted" if "budget exhausted" in outcome.message else "terminal_failed"
    state.update(job.job_id, status=status, message=sanitize(outcome.message, settings.api_key))
    return job.job_id, False, outcome.message


def pop_eligible_attempt(
    queue: collections.deque[ScheduledAttempt],
    now: float,
) -> ScheduledAttempt | None:
    for _ in range(len(queue)):
        scheduled = queue.popleft()
        if scheduled.eligible_at <= now:
            return scheduled
        queue.append(scheduled)
    return None


def run_generation_queue(
    jobs: list[Job],
    settings: Settings,
    state: StateStore,
    deadline: float,
    concurrency: int,
) -> list[tuple[str, bool, str]]:
    if not 1 <= concurrency <= MAX_CONCURRENCY:
        raise ValueError(f"concurrency must be between 1 and {MAX_CONCURRENCY}")
    queue: collections.deque[ScheduledAttempt] = collections.deque(
        ScheduledAttempt(job, 1, 0.0) for job in jobs
    )
    inflight: dict[concurrent.futures.Future[GenerationAttemptResult], ScheduledAttempt] = {}
    results: list[tuple[str, bool, str]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        while queue or inflight:
            now = time.monotonic()
            budget = remaining(deadline)

            if budget > 0:
                while len(inflight) < concurrency:
                    scheduled = pop_eligible_attempt(queue, now)
                    if scheduled is None:
                        break
                    future = executor.submit(
                        submit_generation_attempt,
                        scheduled.job,
                        settings,
                        state,
                        deadline,
                        scheduled.attempt,
                    )
                    inflight[future] = scheduled

            if not inflight:
                if budget <= 0:
                    break
                next_eligible = min(item.eligible_at for item in queue)
                wait_for = min(max(0.0, next_eligible - time.monotonic()), remaining(deadline))
                if wait_for > 0:
                    threading.Event().wait(wait_for)
                continue

            wait_timeout = max(0.0, remaining(deadline))
            if queue and len(inflight) < concurrency:
                next_eligible = min(item.eligible_at for item in queue)
                wait_timeout = min(
                    wait_timeout,
                    max(0.0, next_eligible - time.monotonic()),
                )
            if wait_timeout <= 0:
                wait_timeout = 0.1
            done, _ = concurrent.futures.wait(
                inflight,
                timeout=wait_timeout,
                return_when=concurrent.futures.FIRST_COMPLETED,
            )
            if not done:
                continue

            for future in done:
                scheduled = inflight.pop(future)
                job = scheduled.job
                try:
                    outcome = future.result()
                except Exception as exc:  # noqa: BLE001
                    outcome = GenerationAttemptResult(
                        False,
                        sanitize(str(exc), settings.api_key),
                    )
                if outcome.success:
                    results.append(mark_job_succeeded(job, state, outcome.message))
                    continue
                if (
                    outcome.retryable
                    and scheduled.attempt
                    < min(settings.max_generation_attempts, MAX_GENERATION_ATTEMPTS)
                    and remaining(deadline) > 0
                ):
                    delay = min(MAX_RETRY_AFTER_SECONDS, max(0.0, outcome.retry_after))
                    state.update(
                        job.job_id,
                        status="retry_wait",
                        message=sanitize(outcome.message, settings.api_key),
                        retry_in_seconds=delay,
                    )
                    queue.append(
                        ScheduledAttempt(job, scheduled.attempt + 1, time.monotonic() + delay)
                    )
                    continue
                status = (
                    "budget_exhausted"
                    if "budget exhausted" in outcome.message or remaining(deadline) <= 0
                    else "terminal_failed"
                )
                state.update(
                    job.job_id,
                    status=status,
                    message=sanitize(outcome.message, settings.api_key),
                )
                results.append((job.job_id, False, outcome.message))

    while queue:
        scheduled = queue.popleft()
        message = "time budget exhausted before generation request"
        state.update(scheduled.job.job_id, status="budget_exhausted", message=message)
        results.append((scheduled.job.job_id, False, message))
    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--workflow-clock", required=True, type=Path)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--time-budget-minutes", type=float, default=MAX_TIME_BUDGET_MINUTES)
    parser.add_argument("--rerun", action="append", default=[], metavar="JOB_ID")
    parser.add_argument("--curl", dest="curl_path")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    workflow_clock = args.workflow_clock.resolve()
    try:
        generation_window = require_time_remaining(workflow_clock, "generation")
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from exc
    manifest_path = args.manifest.resolve()
    payload = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if "api_key" in payload or "OPENAI_API_KEY" in payload:
        raise SystemExit("Do not store an API key in the manifest")
    env_path = args.env_file.resolve() if args.env_file else None
    env_values = read_env_file(env_path)
    api_key = os.environ.get("OPENAI_API_KEY") or env_values.get("OPENAI_API_KEY") or ""
    base_url = (
        str(payload.get("base_url") or "").strip()
        or os.environ.get("OPENAI_BASE_URL", "").strip()
        or env_values.get("OPENAI_BASE_URL", "").strip()
    )
    if not base_url:
        raise SystemExit("OPENAI_BASE_URL is missing from the manifest, environment, or .env")
    if not api_key and not args.dry_run:
        raise SystemExit("OPENAI_API_KEY is missing from the environment or local .env")
    model = str(payload.get("model", DEFAULT_MODEL))
    size = str(payload.get("size", DEFAULT_SIZE))
    quality = str(payload.get("quality", DEFAULT_QUALITY))
    output_format = str(payload.get("output_format", DEFAULT_FORMAT))
    if (model, size, quality, output_format) != (
        DEFAULT_MODEL,
        DEFAULT_SIZE,
        DEFAULT_QUALITY,
        DEFAULT_FORMAT,
    ):
        raise SystemExit("This skill runner requires gpt-image-2, 1536x1024, high quality, PNG")
    if not 1 <= args.concurrency <= MAX_CONCURRENCY:
        raise SystemExit(f"--concurrency must be between 1 and {MAX_CONCURRENCY}; default 2")
    if not 0 < args.time_budget_minutes <= MAX_TIME_BUDGET_MINUTES:
        raise SystemExit(
            f"--time-budget-minutes must be positive and no greater than "
            f"{MAX_TIME_BUDGET_MINUTES:.0f}"
        )
    curl_path = args.curl_path or shutil.which("curl.exe") or shutil.which("curl")
    if not curl_path and not args.dry_run:
        raise SystemExit("curl is required")
    settings = Settings(
        model=model,
        size=size,
        quality=quality,
        output_format=output_format,
        max_generation_attempts=max(
            1,
            min(
                MAX_GENERATION_ATTEMPTS,
                int(
                    payload.get(
                        "max_generation_attempts",
                        payload.get("max_attempts", payload.get("max_retries", 2)),
                    )
                ),
            ),
        ),
        max_download_attempts=max(
            1,
            min(DEFAULT_DOWNLOAD_ATTEMPTS, int(payload.get("max_download_attempts", 3))),
        ),
        pending_url_ttl_seconds=max(
            1,
            int(payload.get("pending_url_ttl_seconds", DEFAULT_PENDING_URL_TTL_SECONDS)),
        ),
        base_url=base_url.rstrip("/"),
        api_key=api_key,
        curl_path=curl_path or "curl",
        connect_timeout=max(1, int(payload.get("connect_timeout", 20))),
        generation_timeout=max(1, int(payload.get("generation_timeout", 420))),
        download_timeout=max(
            1,
            min(MAX_DOWNLOAD_TIMEOUT_SECONDS, int(payload.get("download_timeout", 60))),
        ),
    )
    jobs = load_jobs(manifest_path, payload, settings)
    rerun_ids = {safe_id(item) for item in args.rerun}
    unknown = rerun_ids.difference(job.job_id for job in jobs)
    if unknown:
        raise SystemExit(f"Unknown --rerun job id(s): {', '.join(sorted(unknown))}")
    manifest_sha256 = sha256_file(manifest_path)
    state_path = args.state.resolve() if args.state else manifest_path.with_suffix(manifest_path.suffix + ".state.json")
    lock_path = manifest_path.with_suffix(manifest_path.suffix + ".batch.lock")
    if args.dry_run:
        print(f"DRY_RUN jobs={len(jobs)} concurrency={args.concurrency} budget={args.time_budget_minutes:.1f}m")
        for job in jobs:
            print(f"{job.job_id}: {job.output_path}")
        return 0

    try:
        generation_window = require_time_remaining(workflow_clock, "generation")
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from exc
    deadline = time.monotonic() + min(args.time_budget_minutes * 60, generation_window)
    with BatchLock(lock_path):
        state = StateStore(state_path, manifest_sha256)
        results: list[tuple[str, bool, str]] = []
        generation_jobs: list[Job] = []
        for job in jobs:
            prepared = prepare_job(job, settings, state, deadline, job.job_id in rerun_ids)
            if prepared is None:
                generation_jobs.append(job)
                continue
            results.append(prepared)
            print(f"{prepared[0]}: {'OK' if prepared[1] else 'FAILED'} - {prepared[2]}", flush=True)

        generated = run_generation_queue(
            generation_jobs,
            settings,
            state,
            deadline,
            args.concurrency,
        )
        results.extend(generated)
        for result in generated:
            print(f"{result[0]}: {'OK' if result[1] else 'FAILED'} - {result[2]}", flush=True)
        succeeded = sum(1 for _, success, _ in results if success)
        print(f"BATCH_COMPLETE succeeded={succeeded} total={len(results)} state={state_path}")
        return 0 if succeeded == len(results) else 2


if __name__ == "__main__":
    raise SystemExit(main())
