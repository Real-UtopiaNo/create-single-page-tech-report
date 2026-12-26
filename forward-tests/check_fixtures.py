#!/usr/bin/env python3
"""Check the six single-slide inputs offline. This does not generate or grade slides."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Iterator
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parent
TEI = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
CASE_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
GRAPHIC_URL = re.compile(r"images/([a-zA-Z0-9][a-zA-Z0-9._-]*\.png)")
ARTICLES = {"padoc": "新闻3.txt", "openmle": "新闻4.txt", "xpeng": "新闻5.txt"}
CASE_ORDER = (*ARTICLES, "dflash", "flashattention-4", "skillsbench")


def load_cases() -> dict[str, dict]:
    manifest_path = ROOT / "cases.json"
    check_containment(manifest_path, ROOT)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or type(manifest.get("schema_version")) is not int:
        raise ValueError("expected an object with integer schema_version")
    if manifest["schema_version"] != 1:
        raise ValueError("expected schema_version 1")
    entries = manifest.get("cases")
    if not isinstance(entries, list) or not entries:
        raise ValueError("cases must be a nonempty list")

    cases = {}
    for index, case in enumerate(entries):
        case_id = case.get("id") if isinstance(case, dict) else None
        if not isinstance(case_id, str) or not CASE_ID.fullmatch(case_id):
            raise ValueError(f"cases[{index}].id must be a lowercase slug")
        if case_id in cases:
            raise ValueError(f"{case_id}: duplicate ID")
        if not isinstance(case.get("title"), str) or not case["title"].strip():
            raise ValueError(f"{case_id}: title must be nonempty text")
        fixture_hash = case.get("fixture_sha256")
        if not isinstance(fixture_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", fixture_hash):
            raise ValueError(f"{case_id}: missing or invalid fixture_sha256")
        cases[case_id] = case
        if case_id in ARTICLES:
            if case.get("kind") != "article" or case.get("text") != f"sources/{case_id}/final/{ARTICLES[case_id]}":
                raise ValueError(f"{case_id}: unexpected article kind or input path")
            if not str(case.get("source_url")).startswith("https://"):
                raise ValueError(f"{case_id}: invalid source_url")
            continue
        if case.get("kind") != "paper" or not str(case.get("source_pdf_url")).startswith("https://"):
            raise ValueError(f"{case_id}: expected paper and source_pdf_url")
        sha256 = case.get("source_pdf_sha256")
        if not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", sha256):
            raise ValueError(f"{case_id}: source_pdf_sha256 must contain 64 hex digits")
        for field, minimum in (("pdf_pages", 1), ("images", 1), ("body_linked_images", 0)):
            value = case.get(field)
            if type(value) is not int or value < minimum:
                raise ValueError(f"{case_id}: {field} must be an integer >= {minimum}")
        if case["body_linked_images"] > case["images"]:
            raise ValueError(f"{case_id}: body_linked_images exceeds images")
        expected_xml = f"sources/{case_id}/final/{case_id}.xml"
        if case.get("xml") != expected_xml:
            raise ValueError(f"{case_id}: xml must be {expected_xml}")
    if tuple(cases) != CASE_ORDER:
        raise ValueError(f"expected the six cases in order: {', '.join(CASE_ORDER)}")
    return cases


def check_containment(path: Path, directory: Path) -> None:
    try:
        resolved = path.resolve()
    except RuntimeError as error:
        raise ValueError(f"cannot resolve {path.name}: {error}") from error
    if not resolved.is_relative_to(directory.resolve()):
        raise ValueError(f"{path.name} resolves outside {directory.name}")


def article_content(element: ET.Element) -> Iterator[ET.Element]:
    if element.tag == f"{TEI}figure" or (
        element.tag == f"{TEI}div" and element.get("type") == "docling-images"
    ):
        return
    yield element
    for child in element:
        yield from article_content(child)


def check_graphics(tei: ET.Element, image_dir: Path) -> dict[str, str]:
    images_by_target = {}
    for figure in tei.iter(f"{TEI}figure"):
        for graphic in figure.findall(f"{TEI}graphic"):
            url = graphic.get("url", "")
            match = GRAPHIC_URL.fullmatch(url)
            if match is None:
                raise ValueError(f"graphic URL must be a local images/*.png path: {url!r}")
            figure_id = figure.get(XML_ID)
            if not figure_id or figure_id in images_by_target:
                raise ValueError(f"expected one graphic per unique figure xml:id for {url}")
            images_by_target[figure_id] = match[1]
    if sum(1 for _ in tei.iter(f"{TEI}graphic")) != len(images_by_target):
        raise ValueError("each TEI graphic must belong directly to an indexed figure")

    indexed = set(images_by_target.values())
    if len(indexed) != len(images_by_target):
        raise ValueError("multiple graphics index the same image file")
    available = {path.name for path in image_dir.iterdir()}
    problems = []
    if indexed - available:
        problems.append(f"missing images {', '.join(sorted(indexed - available))}")
    if available - indexed:
        problems.append(f"unindexed images {', '.join(sorted(available - indexed))}")
    if problems:
        raise ValueError(". ".join(problems))
    for name in sorted(indexed):
        path = image_dir / name
        check_containment(path, image_dir)
        with path.open("rb") as image:
            header = image.read(len(PNG_SIGNATURE))
            if header == b"version ":
                raise ValueError(f"{name} may be a Git LFS pointer; run git lfs pull in the skill repo")
            if header != PNG_SIGNATURE or not image.read(1):
                raise ValueError(f"invalid PNG signature or empty PNG data for {name}")
    return images_by_target


def check_body_links(content: Iterator[ET.Element], images_by_target: dict[str, str]) -> int:
    linked_images = set()
    for ref in content:
        if ref.tag != f"{TEI}ref" or ref.get("type") not in {"figure", "table"}:
            continue
        target = ref.get("target", "")
        if not target and ref.get("source") != "docling" and ref.get("subtype") != "body-reference":
            continue
        image = images_by_target.get(target[1:]) if target.startswith("#") else None
        if image is None or ref.get("docling-image") != image:
            raise ValueError(f"invalid body visual reference to {target!r} ({ref.get('docling-image')!r})")
        if ref.get("source") != "docling" or ref.get("subtype") != "body-reference":
            raise ValueError(f"expected Docling body-reference metadata for {target}")
        linked_images.add(image)
    return len(linked_images)


def check_paper(xml_path: Path, case: dict) -> None:
    image_dir = xml_path.parent / "images"
    check_containment(image_dir, xml_path.parent)
    expected_final = {xml_path.name, image_dir.name}
    extras = {path.name for path in xml_path.parent.iterdir()} - expected_final
    if extras:
        raise ValueError(f"unexpected files in final: {', '.join(sorted(extras))}")

    tei = ET.parse(xml_path).getroot()
    title = tei.find(f"{TEI}teiHeader/{TEI}fileDesc/{TEI}titleStmt/{TEI}title")
    text = tei.find(f"{TEI}text")
    body = text.find(f"{TEI}body") if text is not None else None
    if tei.tag != f"{TEI}TEI" or title is None or not "".join(title.itertext()).strip():
        raise ValueError("expected a TEI document with a nonempty header title")
    if "".join(title.itertext()).strip() != case["title"]:
        raise ValueError("TEI title does not match cases.json")
    if text is None or body is None or not any(
        element.tag == f"{TEI}p" and "".join(element.itertext()).strip()
        for element in article_content(body)
    ):
        raise ValueError("expected paper body paragraphs outside the Docling image index")

    images_by_target = check_graphics(tei, image_dir)
    counts = {
        "images": len(images_by_target),
        "body_linked_images": check_body_links(article_content(text), images_by_target),
    }
    for field, actual in counts.items():
        if actual != case[field]:
            raise ValueError(f"{field} expected {case[field]}, found {actual}")


def check_article(path: Path, case: dict) -> None:
    if {p.name for p in path.parent.iterdir()} != {path.name}:
        raise ValueError(f"expected only {path.name} in final")
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) < 4 or lines[0] != case["title"] or lines[2] != case["source_url"]:
        raise ValueError("article title or source URL does not match cases.json")
    if not lines[1].strip() or not any(line.strip() for line in lines[3:]):
        raise ValueError("expected article attribution and nonempty body")


def check_case(case_id: str, case: dict) -> None:
    case_dir = ROOT / case_id
    check_containment(case_dir, ROOT)
    prompt = case_dir / "prompt.md"
    check_containment(prompt, case_dir)
    task = prompt.read_text(encoding="utf-8")
    if "create-single-page-tech-report" not in task or f"sources/{case_id}/final/" not in task:
        raise ValueError("prompt.md must specify the skill and this case's source directory")

    article = case["kind"] == "article"
    path = case_dir / case["text" if article else "xml"]
    final = path.parent
    check_containment(final, case_dir)
    check_containment(path, final)
    if article:
        check_article(path, case)
    else:
        check_paper(path, case)

    digest = hashlib.sha256()
    files = [path] if article else [path, *(final / "images").iterdir()]
    for source in sorted(files, key=lambda f: f.relative_to(final).as_posix()):
        digest.update(source.relative_to(final).as_posix().encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(source.read_bytes()).digest())
    if digest.hexdigest() != case["fixture_sha256"]:
        raise ValueError("fixture_sha256 mismatch; check the original text, XML and image bytes")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_id", nargs="?", help="case ID to check (default: all cases)")
    args = parser.parse_args()
    try:
        cases = load_cases()
    except (OSError, ValueError) as error:
        print(f"FAIL cases.json: {error}", file=sys.stderr)
        return 1

    if args.case_id is not None and args.case_id not in cases:
        parser.error(f"unknown case {args.case_id!r}; choose from {', '.join(cases)}")
    selected = [args.case_id] if args.case_id is not None else list(cases)
    failed = False
    for case_id in selected:
        case = cases[case_id]
        try:
            check_case(case_id, case)
        except (OSError, ValueError, ET.ParseError) as error:
            print(f"FAIL {case_id}: {error}", file=sys.stderr)
            failed = True
        else:
            detail = "UTF-8 article" if case["kind"] == "article" else (
                f"{case['images']} images, {case['body_linked_images']} linked in the text"
            )
            print(f"PASS {case_id}: {detail}, SHA-256 verified")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
