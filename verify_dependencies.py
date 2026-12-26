#!/usr/bin/env python3
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from zipfile import BadZipFile


MINIMUM_PYTHON = (3, 10)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check command-line dependencies for create-single-page-tech-report."
    )
    parser.add_argument(
        "--forward-tests", action="store_true",
        help="Also verify the six local forward-test inputs without generating slides.",
    )
    args = parser.parse_args()

    version = sys.version_info
    if version < MINIMUM_PYTHON:
        required = ".".join(str(part) for part in MINIMUM_PYTHON)
        current = f"{version.major}.{version.minor}.{version.micro}"
        print(f"FAIL Python {required}+ is required; found {current}.")
        return 1

    print(f"PASS Python {version.major}.{version.minor}.{version.micro}")
    print("PASS Required Python packages: none (standard library only).")
    root = Path(__file__).resolve().parent
    required = (
        "scripts/normalize_groupability.py",
        "scripts/validate_single_page_report.py",
        "scripts/render.ps1",
        "references/delivery.md",
        "references/layout.md",
        "references/visual-dna.md",
        "references/style-guide.md",
        "assets/official-palette.png",
        "assets/PPT模板.pptx",
        "assets/style/高质量PPT.pptx",
        *(f"assets/style/reference-{page}.png" for page in range(1, 11)),
    )
    missing = [name for name in required if not (root / name).is_file()]
    if missing:
        print("FAIL Restore missing files from the skill package: " + ", ".join(missing))
        return 1
    try:
        from scripts.validate_single_page_report import official_accents, template_guide_issues

        official_accents()
        problems = template_guide_issues(root / "assets/PPT模板.pptx")
        if problems:
            raise ValueError("; ".join(problems))
    except (BadZipFile, ImportError, OSError, ValueError) as exc:
        print(f"FAIL Check the validator, layout palette and assets/PPT模板.pptx: {exc}")
        return 1
    print("PASS Bundled files, official palette, editable template and content guides verified.")
    if args.forward_tests:
        checker = root / "forward-tests" / "check_fixtures.py"
        print("INFO Checking forward-test inputs only. No PPTX is generated or graded.", flush=True)
        check = subprocess.run([sys.executable, "-X", "utf8", str(checker)], check=False)
        if check.returncode:
            return check.returncode
    print(
        "INFO Delivery requires editable PowerPoint authoring and rendering, "
        "two independent reviewers and access to the pinned Humanizer-zh instructions. "
        "These runtime capabilities are not checked here."
    )
    print("INFO The bundled render.ps1 uses PowerPoint on Windows via COM.")
    print(
        "INFO Image generation is optional. When unavailable, use editable native shapes "
        "and disclose the fallback."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
