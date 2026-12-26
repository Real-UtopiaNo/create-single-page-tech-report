#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
import posixpath
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

PRESENTATION_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
DRAWING_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CHART_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
NS = {"a": DRAWING_NS, "p": PRESENTATION_NS, "c": CHART_NS}
LAYOUT = Path(__file__).resolve().parents[1] / "references" / "layout.md"
ACCENT_LIMIT = 3
FILL_TAGS = {
    f"{{{DRAWING_NS}}}{name}"
    for name in ("solidFill", "noFill", "gradFill", "blipFill", "pattFill", "grpFill")
}
LOCK_ELEMENT_TAGS = {
    f"{{{DRAWING_NS}}}spLocks",
    f"{{{DRAWING_NS}}}picLocks",
    f"{{{DRAWING_NS}}}cxnSpLocks",
    f"{{{DRAWING_NS}}}grpSpLocks",
}
EDIT_BLOCKING_LOCKS = {"noGrp", "noMove", "noResize", "noSelect", "noTextEdit"}
TRUE_VALUES = {"1", "true"}
LINE_SPACING_PERCENT = 150_000
STANDARD_WIDESCREEN_CX = 12_192_000
STANDARD_WIDESCREEN_CY = 6_858_000
TEMPLATE_CX = 12_196_763
EMU_PER_PT = 12_700
# Content layout p15:guide positions are eighths of a point. The central
# alignment guide (3841) is deliberately not a boundary.
LEFT, RIGHT, DIVIDER, BOTTOM = (pos / 8 for pos in (326, 7356, 391, 4102))
EMU_PER_INCH = 914_400
TEXT_BODY_TAGS = {
    f"{{{PRESENTATION_NS}}}txBody",
    f"{{{DRAWING_NS}}}txBody",
}


def standard_widescreen_size_issue(
    presentation: ElementTree.Element,
) -> str | None:
    slide_size = presentation.find(f"{{{PRESENTATION_NS}}}sldSz")
    if slide_size is None:
        return "presentation.xml is missing p:sldSz"
    try:
        width = int(slide_size.get("cx", ""))
        height = int(slide_size.get("cy", ""))
    except ValueError:
        return "presentation.xml has non-integer p:sldSz dimensions"
    if width in (STANDARD_WIDESCREEN_CX, TEMPLATE_CX) and height == STANDARD_WIDESCREEN_CY:
        return None
    width_inches = width / EMU_PER_INCH
    height_inches = height / EMU_PER_INCH
    return (
        "presentation.xml uses slide size "
        f"{width} x {height} EMU ({width_inches:.3f} x "
        f"{height_inches:.3f} in); expected PowerPoint standard widescreen "
        f"{STANDARD_WIDESCREEN_CX} x {STANDARD_WIDESCREEN_CY} EMU "
        f"or the supplied template {TEMPLATE_CX} x {STANDARD_WIDESCREEN_CY} EMU. "
        "A matching 16:9 aspect ratio alone is insufficient"
    )


def solid_rgb(parent: ElementTree.Element | None) -> str | None:
    if parent is None:
        return None
    color = parent.find(
        f"{{{DRAWING_NS}}}solidFill/{{{DRAWING_NS}}}srgbClr"
    )
    # Tint, alpha and other transforms can change the same base RGB.
    if color is None or len(color):
        return None
    return color.get("val", "").upper()


def redundant_run_color_count(slide: ElementTree.Element) -> int:
    count = 0
    for paragraph in slide.iter(f"{{{DRAWING_NS}}}p"):
        default_props = paragraph.find(
            f"{{{DRAWING_NS}}}pPr/{{{DRAWING_NS}}}defRPr"
        )
        default_color = solid_rgb(default_props)
        if not default_color:
            continue
        runs = [
            run
            for run in paragraph.findall(f"{{{DRAWING_NS}}}r")
            if run.findtext(f"{{{DRAWING_NS}}}t") is not None
        ]
        if not runs:
            continue
        count += sum(
            1
            for run in runs
            if solid_rgb(run.find(f"{{{DRAWING_NS}}}rPr")) == default_color
        )
    return count


def paragraph_has_text(paragraph: ElementTree.Element) -> bool:
    return any(
        (text.text or "").strip()
        for text in paragraph.iter(f"{{{DRAWING_NS}}}t")
    )


def paragraph_has_explicit_break(paragraph: ElementTree.Element) -> bool:
    if paragraph.find(f".//{{{DRAWING_NS}}}br") is not None:
        return True
    return any(
        "\n" in (text.text or "") or "\r" in (text.text or "")
        for text in paragraph.iter(f"{{{DRAWING_NS}}}t")
    )


def line_spacing_percent(paragraph: ElementTree.Element) -> int | None:
    spacing = paragraph.find(
        f"{{{DRAWING_NS}}}pPr/{{{DRAWING_NS}}}lnSpc/"
        f"{{{DRAWING_NS}}}spcPct"
    )
    if spacing is None:
        return None
    try:
        return int(spacing.get("val", ""))
    except ValueError:
        return None


def multiline_line_spacing_issues(slide: ElementTree.Element) -> list[int | None]:
    issues: list[int | None] = []
    for text_body in (
        element for element in slide.iter() if element.tag in TEXT_BODY_TAGS
    ):
        paragraphs = [
            paragraph
            for paragraph in text_body.findall(f"{{{DRAWING_NS}}}p")
            if paragraph_has_text(paragraph)
        ]
        if len(paragraphs) > 1:
            multiline_paragraphs = paragraphs
        else:
            multiline_paragraphs = [
                paragraph
                for paragraph in paragraphs
                if paragraph_has_explicit_break(paragraph)
            ]
        issues.extend(
            spacing
            for paragraph in multiline_paragraphs
            if (spacing := line_spacing_percent(paragraph))
            != LINE_SPACING_PERCENT
        )
    return issues


def fail(message: str) -> int:
    print(f"FAIL {message}")
    return 1


def parse_xml(archive: ZipFile, member: str) -> ElementTree.Element:
    try:
        return ElementTree.fromstring(archive.read(member))
    except KeyError as exc:
        raise ValueError(f"missing required PPTX part: {member}") from exc
    except ElementTree.ParseError as exc:
        raise ValueError(f"invalid XML in {member}: {exc}") from exc


def official_accents() -> set[str]:
    # Keep the official RGB values in one place, alongside the author guidance.
    layout = LAYOUT.read_text(encoding="utf-8")
    colors = set()
    for family in "蓝黄绿":
        row = re.search(rf"^\|\s*{family}\s*\|([^|\n]+)", layout, re.MULTILINE)
        cells = row[1] if row else ""
        values = re.findall(r"#([0-9A-Fa-f]{6})\b", cells)
        if not values or len(values) != cells.count("#"):
            raise ValueError(f"missing or malformed {family} palette in {LAYOUT}")
        colors.update(value.upper() for value in values)
    return colors


def used_text_fills(body: ElementTree.Element) -> Iterator[ElementTree.Element]:
    # Only inherit a default when a nonempty run actually uses it. A theme
    # color or noFill also overrides an explicit RGB in a lower-priority style.
    for paragraph in body.findall("a:p", NS):
        props = paragraph.find("a:pPr", NS)
        level = int(props.get("lvl", "0")) + 1 if props is not None else 1
        defaults = (
            paragraph.find("a:pPr/a:defRPr", NS),
            body.find(f"a:lstStyle/a:lvl{level}pPr/a:defRPr", NS),
            body.find("a:lstStyle/a:defPPr/a:defRPr", NS),
        )
        for run in paragraph:
            if not run.findtext("a:t", "", NS).strip():
                continue
            yield from run.findall("a:rPr/a:highlight", NS)
            yield from run.findall("a:rPr/a:ln", NS)
            for style in (run.find("a:rPr", NS), *defaults):
                if style is None:
                    continue
                fill = next((child for child in style if child.tag in FILL_TAGS), None)
                if fill is not None:
                    yield fill
                    break


def referenced_charts(archive: ZipFile, slide_part: str, ids: set[str]) -> set[str]:
    folder, filename = posixpath.split(slide_part)
    rels = parse_xml(archive, f"{folder}/_rels/{filename}.rels")
    parts = set()
    for rel in rels:
        if rel.get("Id") not in ids or rel.get("Type") != f"{REL_NS}/chart":
            continue
        target = rel.get("Target", "")
        if (
            rel.get("TargetMode", "Internal") != "Internal"
            or target.startswith("//")
            or ":" in target
        ):
            continue
        parts.add(posixpath.normpath(posixpath.join(folder, target)).lstrip("/"))
    return parts


def visible_rgb(
    archive: ZipFile, slide_part: str, slide: ElementTree.Element
) -> set[str]:
    colors = set()
    chart_ids = set()

    def visit(node: ElementTree.Element) -> None:
        if node.tag.endswith(("}extLst", "}lstStyle", "}endParaRPr")):
            return
        if node.tag in {
            f"{{{PRESENTATION_NS}}}pic",
            f"{{{PRESENTATION_NS}}}style",
            f"{{{DRAWING_NS}}}blipFill",
        }:
            return
        if node.tag.startswith(f"{{{PRESENTATION_NS}}}"):
            nonvisual = node.find("*/p:cNvPr", NS)
            if (
                nonvisual is not None
                and nonvisual.get("hidden", "").lower() in TRUE_VALUES
            ):
                return
        if node.tag.startswith(f"{{{CHART_NS}}}"):
            deleted = node.find("c:delete", NS)
            if deleted is not None and deleted.get("val", "1").lower() in TRUE_VALUES:
                return
            if node.find("c:symbol[@val='none']", NS) is not None:
                return
            if node.tag == f"{{{CHART_NS}}}chart" and (
                rid := node.get(f"{{{REL_NS}}}id")
            ):
                chart_ids.add(rid)
                return
        if node.tag == f"{{{DRAWING_NS}}}ln" and node.get("w") == "0":
            return
        if node.tag == f"{{{DRAWING_NS}}}srgbClr" and not len(node):
            colors.add(node.get("val", "").upper())
        if node.tag in TEXT_BODY_TAGS or node.tag == f"{{{CHART_NS}}}rich":
            for fill in used_text_fills(node):
                visit(fill)
            return
        for child in node:
            # txPr defaults apply to labels supplied by chart data, even
            # without text runs, unless the axis explicitly hides its labels.
            if (
                child.tag == f"{{{CHART_NS}}}txPr"
                and node.find("c:tickLblPos[@val='none']", NS) is not None
            ):
                continue
            visit(child)

    content = slide.find("p:cSld", NS)
    if content is not None:
        visit(content)
    if chart_ids:
        for part in referenced_charts(archive, slide_part, chart_ids):
            visit(parse_xml(archive, part))
    return colors


def relationships(archive: ZipFile, part: str, kind: str) -> dict[str, str]:
    folder, filename = posixpath.split(part)
    rels = f"{folder}/_rels/{filename}.rels"
    if rels not in archive.namelist():
        return {}
    return {
        rel.get("Id"): posixpath.normpath(posixpath.join(folder, rel.get("Target"))).lstrip("/")
        for rel in parse_xml(archive, rels)
        if rel.get("Type") == f"{REL_NS}/{kind}" and rel.get("Target")
        and rel.get("TargetMode", "Internal") == "Internal"
    }


def slide_layout(archive: ZipFile, part: str) -> ElementTree.Element | None:
    target = next(iter(relationships(archive, part, "slideLayout").values()), None)
    return parse_xml(archive, target) if target else None


def missing_guides(layout: ElementTree.Element) -> set[tuple[str, float]]:
    """Read the actual content layout, not the deck's incomplete view guides."""
    guides = {
        (g.get("orient", "vert"), int(g.get("pos", "-1")) / 8)
        for g in layout.findall(".//{*}sldGuideLst/{*}guide")
    }
    return {("vert", LEFT), ("vert", RIGHT), ("horz", DIVIDER), ("horz", BOTTOM)} - guides


def template_guide_issues(path: Path) -> list[str]:
    with ZipFile(path) as archive:
        presentation = parse_xml(archive, "ppt/presentation.xml")
        slides = relationships(archive, "ppt/presentation.xml", "slide")
        if len(slides) != 1 or len(presentation.findall("p:sldIdLst/p:sldId", NS)) != 1:
            return ["expected one template slide"]
        layout = slide_layout(archive, next(iter(slides.values())))
        if layout is None:
            return ["template slide has no layout"]
        if presentation.find(f"p:sldSz[@cx='{TEMPLATE_CX}']", NS) is None:
            return ["template canvas width has changed"]
    return validate(path)


def _pair(xfrm: ElementTree.Element, name: str) -> tuple[float, float]:
    node = xfrm.find(f"a:{name}", NS)
    if node is None:
        raise ValueError(f"missing a:{name}")
    x, y = ("cx", "cy") if name.lower().endswith("ext") else ("x", "y")
    return int(node.get(x, "")) / EMU_PER_PT, int(node.get(y, "")) / EMU_PER_PT


def guide_issues(
    slide: ElementTree.Element, layout: ElementTree.Element | None = None,
    *, allow_header_extras: bool = False,
) -> list[str]:
    """Check slide objects in page coordinates, including nested group transforms."""
    issues = []
    inherited = {}
    if layout is not None:
        for shape in layout.findall("p:cSld/p:spTree/p:sp", NS):
            ph = shape.find("p:nvSpPr/p:nvPr/p:ph", NS)
            if ph is not None:
                inherited[ph.get("idx", "0")] = shape.find("p:spPr/a:xfrm", NS)

    def visit(shape, project, title_group=False):
        nv = shape.find("*/p:cNvPr", NS)
        if nv is None or nv.get("hidden", "").lower() in TRUE_VALUES:
            return
        name = nv.get("name") or f"#{nv.get('id', '?')}"
        ph = shape.find("*/p:nvPr/p:ph", NS)
        is_title = title_group or (ph is not None and ph.get("type") in ("title", "ctrTitle"))
        is_title |= bool(re.fullmatch(r"(?:title|主标题|标题)\s*\d*", name.strip(), re.I))
        group = shape.tag == f"{{{PRESENTATION_NS}}}grpSp"
        if group:
            xf = shape.find("p:grpSpPr/a:xfrm", NS)
        elif shape.tag == f"{{{PRESENTATION_NS}}}graphicFrame":
            xf = shape.find("p:xfrm", NS)
        else:
            xf = shape.find("p:spPr/a:xfrm", NS)
        if xf is None and ph is not None:
            xf = inherited.get(ph.get("idx", "0"))
        if xf is None:
            if ph is not None and not any(t.text for t in shape.iter(f"{{{DRAWING_NS}}}t")):
                return
            issues.append(f"{name}: missing geometry for guide check")
            return
        x, y = _pair(xf, "off")
        w, h = _pair(xf, "ext")
        angle = math.radians(int(xf.get("rot", "0")) / 60000)
        cos, sin = math.cos(angle), math.sin(angle)
        flip_x = -1 if xf.get("flipH") in TRUE_VALUES else 1
        flip_y = -1 if xf.get("flipV") in TRUE_VALUES else 1

        def transform(u, v):
            dx, dy = (u - w / 2) * flip_x, (v - h / 2) * flip_y
            return project(x + w / 2 + dx * cos - dy * sin, y + h / 2 + dx * sin + dy * cos)

        if group:
            if xf.find("a:chExt", NS) is None:
                issues.append(f"{name}: missing group child coordinates")
                return
            ox, oy = _pair(xf, "chOff")
            cw, ch = _pair(xf, "chExt")
            # A purely vertical or horizontal group may have one zero extent.
            def child_project(u, v):
                return transform((u - ox) * w / (cw or w or 1), (v - oy) * h / (ch or h or 1))

            for child in shape:
                visit(child, child_project, is_title)
            return

        xs, ys = zip(*(transform(u, v) for u in (0, w) for v in (0, h)))
        left, top, right, bottom = min(xs), min(ys), max(xs), max(ys)
        # A multi-page deck may also have a running header or navigation above the divider.
        header = is_title or (allow_header_extras and bottom <= DIVIDER and
                              shape.find("p:txBody", NS) is not None)
        low, high = (0, DIVIDER) if header else (DIVIDER, BOTTOM)
        violations = []
        for edge, value, limit, sign in (
            ("left", left, LEFT, -1), ("right", right, RIGHT, 1),
            ("top", top, low, -1), ("bottom", bottom, high, 1),
        ):
            if sign * (value - limit) > 1 / EMU_PER_PT:
                violations.append(f"{edge} {value:.3f} pt (limit {limit:g})")
        if violations:
            zone = "title" if header else "content"
            issues.append(f"{name}: {zone} outside guides: " + ", ".join(violations))

    for shape in slide.findall("p:cSld/p:spTree/*", NS):
        visit(shape, lambda x, y: (x, y))
    return issues


def selected_pages(selection: str | None, count: int) -> list[int]:
    if not count:
        raise ValueError("no slides to check")
    if selection is None:
        return list(range(1, count + 1))
    pages = set()
    for item in selection.split(","):
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", item.strip())
        if not m:
            raise ValueError(f"invalid page range: {item}")
        first, last = int(m[1]), int(m[2] or m[1])
        if not 1 <= first <= last <= count:
            raise ValueError(f"page range {item} outside 1-{count} or reversed")
        pages.update(range(first, last + 1))
    return sorted(pages)


def validate(path: Path, *, guides_only: bool = False, slides: str | None = None) -> list[str]:
    errors: list[str] = []
    try:
        with ZipFile(path) as archive:
            names = set(archive.namelist())
            for required in ("[Content_Types].xml", "ppt/presentation.xml"):
                if required not in names:
                    errors.append(f"missing required PPTX part: {required}")

            if errors:
                return errors

            presentation = parse_xml(archive, "ppt/presentation.xml")
            if size_issue := standard_widescreen_size_issue(presentation):
                errors.append(size_issue)
            slide_ids = presentation.findall(f".//{{{PRESENTATION_NS}}}sldId")
            if guides_only:
                by_id = relationships(archive, "ppt/presentation.xml", "slide")
                for page in selected_pages(slides, len(slide_ids)):
                    part = by_id.get(slide_ids[page - 1].get(f"{{{REL_NS}}}id"))
                    if not part:
                        raise ValueError(f"P{page}: missing slide relationship")
                    issues = guide_issues(
                        parse_xml(archive, part), slide_layout(archive, part),
                        allow_header_extras=True,
                    )
                    errors.extend(f"P{page}: {issue}" for issue in issues)
                return errors
            slide_parts = sorted(
                name
                for name in names
                if name.startswith("ppt/slides/slide") and name.endswith(".xml")
            )

            if len(slide_ids) != 1:
                errors.append(
                    f"presentation.xml declares {len(slide_ids)} slides; exactly 1 is required"
                )
            if len(slide_parts) != 1:
                errors.append(
                    f"archive contains {len(slide_parts)} slide XML parts; exactly 1 is required"
                )

            palette = official_accents()
            for slide_part in slide_parts:
                slide = parse_xml(archive, slide_part)
                layout = slide_layout(archive, slide_part)
                if layout is not None and (missing := missing_guides(layout)):
                    errors.append(
                        f"{slide_part} missing native layout guides in pt: {sorted(missing)}; "
                        "run scripts/normalize_groupability.py before validation"
                    )
                for issue in guide_issues(slide, layout):
                    errors.append(f"{slide_part}: {issue}")
                accents = visible_rgb(archive, slide_part, slide) & palette
                if len(accents) > ACCENT_LIMIT:
                    values = ", ".join(f"#{value}" for value in sorted(accents))
                    errors.append(
                        f"{slide_part} uses {len(accents)} distinct official blue, "
                        f"yellow and green accent colors (maximum {ACCENT_LIMIT}): {values}"
                    )
                timing_nodes = slide.findall(f".//{{{PRESENTATION_NS}}}timing")
                if timing_nodes:
                    errors.append(
                        f"{slide_part} contains PowerPoint timing/animation nodes"
                    )
                blocking_locks = [
                    (element, attribute)
                    for element in slide.iter()
                    if element.tag in LOCK_ELEMENT_TAGS
                    for attribute in EDIT_BLOCKING_LOCKS
                    if element.get(attribute, "").lower() in TRUE_VALUES
                ]
                if blocking_locks:
                    attributes = ", ".join(
                        sorted({attribute for _, attribute in blocking_locks})
                    )
                    errors.append(
                        f"{slide_part} contains {len(blocking_locks)} active "
                        f"edit-blocking lock(s) ({attributes}); run "
                        "scripts/normalize_groupability.py before validation"
                    )
                redundant_colors = redundant_run_color_count(slide)
                if redundant_colors:
                    errors.append(
                        f"{slide_part} contains {redundant_colors} redundant run-level "
                        "color override(s) matching the paragraph default; these make "
                        "whole-textbox recoloring inconvenient. Run "
                        "scripts/normalize_groupability.py before validation"
                    )
                spacing_issues = multiline_line_spacing_issues(slide)
                if spacing_issues:
                    actual_values = ", ".join(
                        "missing" if value is None else str(value)
                        for value in spacing_issues
                    )
                    errors.append(
                        f"{slide_part} contains {len(spacing_issues)} multiline "
                        "paragraph(s) without explicit 150% line spacing "
                        f"(expected spcPct={LINE_SPACING_PERCENT}; found "
                        f"{actual_values})"
                    )
    except BadZipFile:
        errors.append("file is not a valid ZIP-based PPTX package")
    except OSError as exc:
        errors.append(f"cannot read file: {exc}")
    except ValueError as exc:
        errors.append(str(exc))

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate the machine-checkable contract of a single-page technical report."
    )
    parser.add_argument("pptx", type=Path, help="Path to the PowerPoint .pptx file")
    parser.add_argument("--guides-only", action="store_true",
                        help="Check canvas and content-page bounds only, allowing multiple slides")
    parser.add_argument("--slides", help="Content pages in presentation order, e.g. 3-9,11-31")
    args = parser.parse_args()
    if args.slides is not None and not args.guides_only:
        parser.error("--slides requires --guides-only")

    path = args.pptx.resolve()
    if path.suffix.lower() != ".pptx":
        return fail(f"expected a .pptx file: {path}")
    if not path.is_file():
        return fail(f"file does not exist: {path}")

    errors = validate(path, guides_only=args.guides_only, slides=args.slides)
    if errors:
        for error in errors:
            print(f"FAIL {error}")
        return 1

    print(f"PASS guide bounds in pt: x={LEFT}..{RIGHT}, divider={DIVIDER}, bottom={BOTTOM}. "
          "Check the rendered text, strokes, inherited artwork and labels separately.")
    if args.guides_only:
        return 0
    print(
        "PASS valid widescreen single-slide PPTX without animation timing nodes, active "
        "edit-blocking locks, redundant run-level colors, or detectable multiline "
        f"text lacking explicit 150% line spacing: {path}"
    )
    print(
        "INFO Template or standard widescreen physical size verified. "
        f"At most {ACCENT_LIMIT} explicit official blue, yellow and green RGB values detected. "
        "Manually review title semantics, evidence boundaries, fonts, body font size, "
        "colors (including theme, transformed, automatic and off-palette colors), "
        "overflow, overlap, chart clarity, the bottom insight, and 150% line "
        "spacing for text that wraps visually without explicit XML line breaks."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
