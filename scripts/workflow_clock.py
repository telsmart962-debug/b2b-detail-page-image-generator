#!/usr/bin/env python3
"""Create and enforce one shared 30-minute workflow deadline."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import time
from pathlib import Path
from typing import Any


TOTAL_LIMIT_SECONDS = 30 * 60
GENERATION_CUTOFF_SECONDS = 27 * 60


def utc_text(epoch_seconds: float) -> str:
    return dt.datetime.fromtimestamp(epoch_seconds, dt.timezone.utc).isoformat(timespec="seconds")


def atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def new_clock(now: float | None = None) -> dict[str, Any]:
    started = time.time() if now is None else float(now)
    generation_cutoff = started + GENERATION_CUTOFF_SECONDS
    deadline = started + TOTAL_LIMIT_SECONDS
    return {
        "schema_version": 1,
        "started_at_epoch": started,
        "started_at": utc_text(started),
        "generation_cutoff_epoch": generation_cutoff,
        "generation_cutoff": utc_text(generation_cutoff),
        "deadline_epoch": deadline,
        "deadline": utc_text(deadline),
    }


def load_clock(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        started = float(payload["started_at_epoch"])
        generation_cutoff = float(payload["generation_cutoff_epoch"])
        deadline = float(payload["deadline_epoch"])
    except (FileNotFoundError, KeyError, TypeError, ValueError, json.JSONDecodeError, OSError) as exc:
        raise ValueError(f"Invalid or missing workflow clock: {path}") from exc
    if not started <= generation_cutoff <= deadline:
        raise ValueError(f"Invalid workflow clock ordering: {path}")
    if abs((generation_cutoff - started) - GENERATION_CUTOFF_SECONDS) > 0.001:
        raise ValueError(f"Workflow clock has the wrong generation window: {path}")
    if abs((deadline - started) - TOTAL_LIMIT_SECONDS) > 0.001:
        raise ValueError(f"Workflow clock has the wrong total window: {path}")
    return payload


def start_or_resume_clock(path: Path, now: float | None = None) -> tuple[dict[str, Any], bool]:
    current = time.time() if now is None else float(now)
    try:
        payload = load_clock(path)
    except ValueError:
        payload = new_clock(current)
        atomic_json(path, payload)
        return payload, True
    if current >= float(payload["deadline_epoch"]):
        payload = new_clock(current)
        atomic_json(path, payload)
        return payload, True
    return payload, False


def seconds_remaining(path: Path, phase: str, now: float | None = None) -> float:
    payload = load_clock(path)
    current = time.time() if now is None else float(now)
    if float(payload["started_at_epoch"]) > current + 5:
        raise ValueError(f"Workflow clock starts in the future: {path}")
    key = "generation_cutoff_epoch" if phase == "generation" else "deadline_epoch"
    return float(payload[key]) - current


def require_time_remaining(path: Path, phase: str = "total", now: float | None = None) -> float:
    remaining = seconds_remaining(path, phase, now)
    if remaining <= 0:
        label = "generation" if phase == "generation" else "30-minute workflow"
        raise RuntimeError(f"{label} deadline has expired; start a resume run with a new clock")
    return remaining


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "status"))
    parser.add_argument("--clock", required=True, type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    path = args.clock.resolve()
    if args.action == "start":
        payload, created = start_or_resume_clock(path)
        print(
            f"WORKFLOW_CLOCK {'STARTED' if created else 'RESUMED'} "
            f"deadline={payload['deadline']} path={path}"
        )
        return 0
    try:
        generation = seconds_remaining(path, "generation")
        total = seconds_remaining(path, "total")
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    print(
        f"WORKFLOW_CLOCK generation_remaining={max(0.0, generation):.1f}s "
        f"total_remaining={max(0.0, total):.1f}s path={path}"
    )
    return 0 if total > 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
