#!/usr/bin/env python3
"""Run the small repeatable BloodyTabs startup and mock TUI baseline."""

import argparse
import json
import os
import platform
import re
import statistics
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = os.path.join(REPO, "tests", "integration", "performance_baseline.py")
STARTUP = os.path.join(REPO, "tests", "integration", "startup_latency_audit.py")


def run(args):
    try:
        return subprocess.run(args, cwd=REPO, check=True, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout
    except subprocess.CalledProcessError as error:
        raise RuntimeError(error.stdout or str(error)) from error


def median(values):
    return round(statistics.median(values), 3) if values else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--sizes", default="100,1000,5000")
    parser.add_argument("--json-out", help="write metadata and raw trial results as JSON")
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be at least 1")
    sizes = [int(part) for part in args.sizes.split(",") if part.strip()]
    if not sizes or any(size < 1 for size in sizes):
        parser.error("--sizes must be a comma-separated list of positive tab counts")

    rev = run(["git", "rev-parse", "HEAD"]).strip()
    dirty = bool(run(["git", "status", "--porcelain"]).strip())
    try:
        blood_version = run(["blood", "--version"]).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        blood_version = "unavailable (see blood --version)"
    metadata = {
        "commit": rev,
        "dirty": dirty,
        "machine": platform.machine(),
        "os": platform.platform(),
        "blood_version": blood_version,
        "build_flags": "blood build defaults; no explicit --dev/--release/--opt/--lto flags",
        "build_commands": ["blood build", "blood build bloodytabs.host.main -o bloodytabs-host"],
        "trials": args.trials,
        "sizes_per_instance": sizes,
        "mock_terminal_rows_cols": [30, 140],
        "synthetic_terminal_rows_cols": [36, 160],
    }
    raw = {"metadata": metadata, "mock_tui_runs": [], "synthetic_runs": []}
    with tempfile.TemporaryDirectory(prefix="bt-baseline-") as temp:
        for trial in range(1, args.trials + 1):
            out = run([sys.executable, BASELINE])
            start = re.search(r"BASELINE startup_ms=([\d.]+)", out)
            idle = re.search(r"BASELINE idle_cpu_percent=([\d.]+) idle_rss_mb=([\d.]+)", out)
            input_line = re.search(
                r"BASELINE input_to_render_ms_avg=([\d.]+) p95=([\d.]+) max=([\d.]+) samples=(\d+)", out
            )
            if not (start and idle and input_line):
                raise RuntimeError("could not parse mock baseline output:\n" + out)
            raw["mock_tui_runs"].append({
                "trial": trial,
                "startup_to_mock_fixture_ms": float(start.group(1)),
                "idle_cpu_percent_one_core": float(idle.group(1)),
                "idle_rss_mb": float(idle.group(2)),
                "input_to_render_avg_ms": float(input_line.group(1)),
                "input_to_render_p95_ms": float(input_line.group(2)),
                "input_to_render_max_ms": float(input_line.group(3)),
                "input_samples": int(input_line.group(4)),
            })

            json_path = os.path.join(temp, f"synthetic-{trial}.json")
            out = run([sys.executable, STARTUP, "--suite", "synthetic",
                       "--sizes", ",".join(map(str, sizes)), "--json-out", json_path,
                       "--label", f"baseline-trial-{trial}"])
            with open(json_path, encoding="utf-8") as source:
                rows = json.load(source)["rows"]
            raw["synthetic_runs"].append({"trial": trial, "rows": rows, "stdout": out})

    mock = raw["mock_tui_runs"]
    summary = {
        "mock_tui_only": {
            key: median([row[field] for row in mock])
            for key, field in (
                ("startup_to_mock_fixture_ms", "startup_to_mock_fixture_ms"),
                ("idle_cpu_percent_one_core", "idle_cpu_percent_one_core"),
                ("idle_rss_mb", "idle_rss_mb"),
                ("input_to_render_avg_ms", "input_to_render_avg_ms"),
                ("input_to_render_p95_ms", "input_to_render_p95_ms"),
            )
        },
        "synthetic_whole_pipeline_by_instance_and_tab_count": {},
    }
    groups = {}
    for trial in raw["synthetic_runs"]:
        for row in trial["rows"]:
            if row.get("instances") not in (1, 2) or row.get("tabs_per_instance") not in sizes:
                continue
            key = (row["instances"], row["tabs_per_instance"])
            groups.setdefault(key, []).append(row)
    for (instances, tabs), rows in sorted(groups.items()):
        initial = [row["initial_tui_frame_ms"] for row in rows if row.get("initial_tui_frame_ms") is not None]
        populated = [row["first_populated_frame_ms"] for row in rows if row.get("first_populated_frame_ms") is not None]
        gaps = [b - a for a, b in zip(initial, populated)]
        summary["synthetic_whole_pipeline_by_instance_and_tab_count"][f"{instances}x{tabs}"] = {
            "trial_samples": len(rows),
            "initial_tui_frame_from_launch_ms_median": median(initial),
            "first_populated_frame_from_launch_ms_median": median(populated),
            "initial_to_populated_gap_ms_median": median(gaps),
        }
    raw["summary"] = summary
    print(json.dumps({"metadata": metadata, "summary": summary}, indent=2, sort_keys=True))
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as target:
            json.dump(raw, target, indent=2, sort_keys=True)
            target.write("\n")


if __name__ == "__main__":
    main()
