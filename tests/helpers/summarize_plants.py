#!/usr/bin/env python3
"""Run the undetected endpoint scripts for multiple plants and summarize the results.

For every subfolder of the plants directory which contains an
api_endpoint_data.json file, this script runs find_undetected_endpoints.py and
find_undetected_writable_endpoints.py with their default filters. The reports
of both scripts are written into the subfolder, and a summary of all missing
endpoints of all plants is written to a single Markdown file.
"""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HELPERS_DIR = Path(__file__).parent
FIXTURE_NAME = "api_endpoint_data.json"

# (key, script, report file name, section title)
REPORTS = [
    (
        "general",
        "find_undetected_endpoints.py",
        "undetected_endpoints.md",
        "Undetected endpoints",
    ),
    (
        "writable",
        "find_undetected_writable_endpoints.py",
        "undetected_writable_endpoints.md",
        "Writable endpoints not detected as writable",
    ),
]


@dataclass
class PlantResult:
    """Results of both scripts for one plant."""

    name: str
    reports: dict[str, dict] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)


def run_script(
    script: str, fixture: Path, report: Path, json_output: Path
) -> tuple[dict | None, str | None]:
    """Run one script and return its JSON data, or the error output."""
    process = subprocess.run(
        [
            sys.executable,
            str(HELPERS_DIR / script),
            "--endpoint-data",
            str(fixture),
            "--output",
            str(report),
            "--json-output",
            str(json_output),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if process.returncode != 0 or not json_output.exists():
        output = (process.stderr or process.stdout).strip().splitlines()
        return None, "\n".join(output[-5:]) or f"exit code {process.returncode}"
    return json.loads(json_output.read_text(encoding="utf-8")), None


def process_plant(plant_dir: Path, tmp_dir: Path) -> PlantResult:
    """Run both scripts for a plant."""
    result = PlantResult(plant_dir.name)
    for key, script, report_name, _ in REPORTS:
        data, error = run_script(
            script,
            plant_dir / FIXTURE_NAME,
            plant_dir / report_name,
            tmp_dir / f"{plant_dir.name}_{key}.json",
        )
        if data is not None:
            result.reports[key] = data
        else:
            result.errors[key] = error or "unknown error"
    return result


def escape_cell(text: str) -> str:
    """Escape text for usage in a Markdown table cell."""
    return text.replace("|", "\\|").replace("\r", "").replace("\n", "<br>")


def count_rows(report: dict | None) -> int | None:
    """Return the number of reported endpoints of a report."""
    if report is None:
        return None
    return sum(len(rows) for rows in report["rows_by_reason"].values())


def anchor(title: str) -> str:
    """Return the GitHub style anchor of a heading."""
    return "".join(
        c for c in title.lower().replace(" ", "-") if c.isalnum() or c in "-_"
    )


def aggregate_section(
    lines: list[str], results: list[PlantResult], key: str, title: str
) -> None:
    """Append a section with all endpoints of one report type of all plants."""
    # category -> endpoint name -> list of (plant, row)
    grouped: dict[str, dict[str, list[tuple[str, dict]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for result in results:
        report = result.reports.get(key)
        if report is None:
            continue
        for category, rows in report["rows_by_reason"].items():
            for row in rows:
                grouped[category][row["name"]].append((result.name, row))

    lines += ["", f"## {title}", ""]
    if not grouped:
        lines.append("No endpoints reported for any plant.")
        return

    categories = sorted(
        grouped.items(),
        key=lambda item: (-sum(len(v) for v in item[1].values()), item[0]),
    )
    lines += ["| Category | Endpoints | Plants |", "|---|---:|---:|"]
    for category, endpoints in categories:
        occurrences = [entry for entries in endpoints.values() for entry in entries]
        plants = {plant for plant, _ in occurrences}
        lines.append(
            f"| [{escape_cell(category)}](#{anchor(f'{title}: {category}')}) "
            f"| {len(occurrences)} | {len(plants)} |"
        )

    for category, endpoints in categories:
        lines += [
            "",
            f"### {title}: {category}",
            "",
            "| Endpoint | Plants | URIs | Details | Example var value | Example varinfo |",
            "|---|---|---|---|---|---|",
        ]
        for name, entries in sorted(
            endpoints.items(), key=lambda item: (-len(item[1]), item[0])
        ):
            plants = sorted({plant for plant, _ in entries})
            uris = sorted({row["uri"] for _, row in entries})
            details = list(dict.fromkeys(row["details"] for _, row in entries))
            notes = list(
                dict.fromkeys(note for _, row in entries for note in row["notes"])
            )
            details_text = "<br>".join(d for d in details if d)
            if notes:
                details_text += "<br>" + "<br>".join(f"*{note}*" for note in notes[:3])
                if len(notes) > 3:
                    details_text += f"<br>*… {len(notes) - 3} more notes*"
            example = entries[0][1]
            lines.append(
                "| "
                + " | ".join(
                    [
                        escape_cell(name),
                        f"{len(plants)}: " + ", ".join(plants),
                        ", ".join(f"`{uri}`" for uri in uris),
                        escape_cell(details_text),
                        escape_cell(example["var"]),
                        escape_cell(example["varinfo"]),
                    ]
                )
                + " |"
            )


def write_summary(output: Path, results: list[PlantResult]) -> None:
    """Write the summary Markdown file."""
    output_dir = output.parent.resolve()

    def link(plant: str, report_name: str, text: str) -> str:
        return (
            f"[{text}]({os.path.relpath(output_dir / plant / report_name, output_dir)})"
        )

    lines = [
        "# Undetected endpoints of all plants",
        "",
        (
            "Generated by `tests/helpers/summarize_plants.py`, using the default "
            "filters of `find_undetected_endpoints.py` and "
            "`find_undetected_writable_endpoints.py`."
        ),
        "",
        "## Plants",
        "",
        "| Plant | Mode | Menu URIs | Detected URIs | Undetected | Writable not detected as writable |",
        "|---|---|---:|---:|---:|---:|",
    ]
    total = {"general": 0, "writable": 0}
    for result in results:
        general = result.reports.get("general")
        cells = [result.name]
        if general is not None:
            stats = general["stats"]
            cells += [
                str(stats.get("Discovery mode", "?")),
                str(stats.get("Unique URIs in menu", "?")),
                str(stats.get("Detected URIs", "?")),
            ]
        else:
            cells += ["?", "?", "?"]
        for key, _, report_name, _ in REPORTS:
            count = count_rows(result.reports.get(key))
            if count is None:
                cells.append("**error**")
            else:
                total[key] += count
                cells.append(link(result.name, report_name, str(count)))
        lines.append("| " + " | ".join(cells) + " |")
    lines.append(
        f"| **Total ({len(results)} plants)** | | | | **{total['general']}** "
        f"| **{total['writable']}** |"
    )

    for key, _, _, title in REPORTS:
        aggregate_section(lines, results, key, title)

    errors = [
        (result.name, key, error)
        for result in results
        for key, error in result.errors.items()
    ]
    if errors:
        lines += ["", "## Errors", "", "| Plant | Report | Error |", "|---|---|---|"]
        lines.extend(
            f"| {plant} | {key} | {escape_cell(error)} |"
            for plant, key, error in errors
        )

    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(
        description="Run the undetected endpoint scripts for all plants and summarize the results",
    )
    parser.add_argument(
        "--plants-dir",
        type=Path,
        default=HELPERS_DIR.parent / "plants",
        help="Directory with one subfolder per plant (default: tests/plants)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Summary Markdown path (default: <plants-dir>/SUMMARY.md)",
    )
    parser.add_argument(
        "-j",
        "--jobs",
        type=int,
        default=os.cpu_count() or 1,
        help="Number of plants to process in parallel (default: number of CPUs)",
    )
    args = parser.parse_args()
    output = args.output or args.plants_dir / "SUMMARY.md"

    plant_dirs = sorted(
        path.parent for path in args.plants_dir.glob(f"*/{FIXTURE_NAME}")
    )
    if not plant_dirs:
        print(f"ERROR: no */{FIXTURE_NAME} found in {args.plants_dir}", file=sys.stderr)
        return 1
    print(f"Processing {len(plant_dirs)} plants with {args.jobs} parallel jobs...")

    with (
        tempfile.TemporaryDirectory() as tmp,
        ThreadPoolExecutor(max_workers=args.jobs) as executor,
    ):
        futures = [
            executor.submit(process_plant, plant_dir, Path(tmp))
            for plant_dir in plant_dirs
        ]
        results = []
        for future in futures:
            result = future.result()
            counts = ", ".join(
                f"{key}: {count_rows(result.reports.get(key)) if key in result.reports else 'ERROR'}"
                for key, *_ in REPORTS
            )
            print(f"  {result.name}: {counts}")
            results.append(result)

    write_summary(output, results)
    print(f"✓ Wrote summary to {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
