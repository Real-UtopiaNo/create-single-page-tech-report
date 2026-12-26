from __future__ import annotations

import importlib.util
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "assets" / "PPT模板.pptx"
spec = importlib.util.spec_from_file_location("validator", ROOT / "scripts" / "validate_single_page_report.py")
assert spec and spec.loader
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
NS = v.NS
normalizer_spec = importlib.util.spec_from_file_location(
    "normalizer", ROOT / "scripts" / "normalize_groupability.py"
)
assert normalizer_spec and normalizer_spec.loader
normalizer = importlib.util.module_from_spec(normalizer_spec)
normalizer_spec.loader.exec_module(normalizer)


def load_slide():
    with ZipFile(TEMPLATE) as archive:
        return v.parse_xml(archive, "ppt/slides/slide1.xml")


def move(shape, x, y, width, height):
    xf = shape.find("*/a:xfrm", NS)
    xf.find("a:off", NS).attrib.update(x=str(round(x * 12700)), y=str(round(y * 12700)))
    xf.find("a:ext", NS).attrib.update(cx=str(round(width * 12700)), cy=str(round(height * 12700)))


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.slide = load_slide()
        self.tree = self.slide.find("p:cSld/p:spTree", NS)
        self.title, self.band, self.text = self.tree.findall("p:sp", NS)

    def test_template_has_native_boundaries_and_passes_normal_delivery_checks(self):
        self.assertEqual(v.template_guide_issues(TEMPLATE), [])
        self.assertEqual(v.validate(TEMPLATE, guides_only=True), [])

    def test_template_bottom_spacing(self):
        height = v.STANDARD_WIDESCREEN_CY / v.EMU_PER_PT
        self.assertEqual(height - v.BOTTOM, 27.25)
        footer = self.tree.find("p:grpSp/p:grpSpPr/a:xfrm", NS)
        top = int(footer.find("a:off", NS).get("y")) / v.EMU_PER_PT
        bar_height = int(footer.find("a:ext", NS).get("cy")) / v.EMU_PER_PT
        self.assertEqual(bar_height, 42)
        self.assertEqual(height - (top + bar_height), 39)

    def test_restore_lost_guides_without_modifying_slide_or_duplicating_existing_guides(self):
        with TemporaryDirectory() as folder:
            draft = Path(folder) / "draft.pptx"
            with ZipFile(TEMPLATE) as src, ZipFile(draft, "w") as out:
                layout_part = normalizer.single_layout_part(src)
                for part in src.namelist():
                    data = src.read(part)
                    if part == layout_part:
                        layout = ET.fromstring(data)
                        guides = layout.find(".//{*}sldGuideLst")
                        guides.remove(guides.find(f"{{*}}guide[@pos='{int(v.BOTTOM * 8)}']"))
                        data = ET.tostring(layout)
                    out.writestr(part, data)
            self.assertTrue(any("missing native" in error for error in v.validate(draft)))
            normalizer.normalize_pptx(draft, draft)
            self.assertEqual(v.validate(draft), [])
            with ZipFile(draft) as restored, ZipFile(TEMPLATE) as original:
                self.assertEqual(restored.read("ppt/slides/slide1.xml"), original.read("ppt/slides/slide1.xml"))
                self.assertEqual(len(v.parse_xml(restored, layout_part).findall(".//{*}guide")), 5)
            once = draft.read_bytes()
            normalizer.normalize_pptx(draft, draft)
            self.assertEqual(draft.read_bytes(), once)

    def test_edges_are_inclusive_and_center_is_not_a_barrier(self):
        move(self.title, 40.75, 0, 878.75, 48.875)
        move(self.band, 40.75, 48.875, 878.75, v.BOTTOM - v.DIVIDER)
        self.assertEqual(v.guide_issues(self.slide), [])

    def test_title_overhang_and_each_content_edge(self):
        move(self.title, 42, 10, 600, 39)
        self.assertIn("title outside guides: bottom", v.guide_issues(self.slide)[0])
        move(self.title, 42, 5, 600, 38)
        for edge, box in [
            ("left", (40, 55, 400, 28)), ("right", (42, 55, 878, 28)),
            ("top", (42, 48, 400, 28)), ("bottom", (42, 502, 400, 11)),
        ]:
            with self.subTest(edge=edge):
                move(self.text, *box)
                issue, = v.guide_issues(self.slide)
                self.assertIn("概览定义", issue)
                self.assertIn(f"content outside guides: {edge}", issue)

    def test_rotated_and_hidden_shapes(self):
        move(self.text, 60, 55, 130, 10)
        self.text.find("p:spPr/a:xfrm", NS).set("rot", "5400000")
        self.assertIn("top", v.guide_issues(self.slide)[0])
        self.text.find("p:nvSpPr/p:cNvPr", NS).set("hidden", "1")
        self.assertEqual(v.guide_issues(self.slide), [])

    def test_shifted_group_child_can_escape_even_when_group_frame_fits(self):
        group = self.tree.find("p:grpSp", NS)
        move(group, 42, v.BOTTOM - 42, 435, 42)
        self.assertEqual(v.guide_issues(self.slide), [])
        label = group.find("p:sp", NS)
        move(label, 27, 490, 42, 42)
        issue, = v.guide_issues(self.slide)
        self.assertIn("洞察启示标签", issue)
        self.assertIn("bottom", issue)

    def test_graphic_frame_uses_presentation_transform(self):
        self.tree.append(ET.fromstring(f"""
          <p:graphicFrame xmlns:p="{v.PRESENTATION_NS}" xmlns:a="{v.DRAWING_NS}">
            <p:nvGraphicFramePr><p:cNvPr id="42" name="图表"/></p:nvGraphicFramePr>
            <p:xfrm><a:off x="9000000" y="700000"/><a:ext cx="3000000" cy="800000"/></p:xfrm>
          </p:graphicFrame>"""))
        issue, = v.guide_issues(self.slide)
        self.assertIn("图表: content outside guides: right", issue)

    def test_multislide_selection_respects_relationship_order_and_stays_opt_in(self):
        move(self.text, 42, v.BOTTOM - 5, 300, 10)
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr("[Content_Types].xml", "<Types/>")
            z.writestr("ppt/presentation.xml", f"""
                <p:presentation xmlns:p="{v.PRESENTATION_NS}" xmlns:r="{v.REL_NS}">
                  <p:sldIdLst><p:sldId r:id="a"/><p:sldId r:id="b"/></p:sldIdLst>
                  <p:sldSz cx="12192000" cy="6858000"/>
                </p:presentation>""")
            z.writestr("ppt/_rels/presentation.xml.rels", f"""
                <Relationships>
                <Relationship Id="a" Type="{v.REL_NS}/slide" Target="slides/slide2.xml"/>
                <Relationship Id="b" Type="{v.REL_NS}/slide" Target="slides/slide1.xml"/>
                </Relationships>""")
            z.writestr("ppt/slides/slide1.xml", ET.tostring(self.slide))
            z.writestr("ppt/slides/slide2.xml", ET.tostring(load_slide()))
        self.assertEqual(v.validate(buf, guides_only=True, slides="1"), [])
        issue, = v.validate(buf, guides_only=True, slides="1-2")
        self.assertTrue(issue.startswith("P2:"))
        self.assertTrue(any("exactly 1" in msg for msg in v.validate(buf)))
        self.assertTrue(v.validate(buf, guides_only=True, slides="3"))
