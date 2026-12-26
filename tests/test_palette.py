from __future__ import annotations

import importlib.util
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

path = (
    Path(__file__).resolve().parents[1] / "scripts" / "validate_single_page_report.py"
)
spec = importlib.util.spec_from_file_location(path.stem, path)
assert spec and spec.loader
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)

NS = (
    f'xmlns:p="{validator.PRESENTATION_NS}" xmlns:a="{validator.DRAWING_NS}" '
    f'xmlns:c="{validator.CHART_NS}" xmlns:r="{validator.REL_NS}"'
)
CHART_TYPE = f"{validator.REL_NS}/chart"


def fill(rgb: str) -> str:
    return f'<a:solidFill><a:srgbClr val="{rgb}"/></a:solidFill>'


def shape(rgb: str) -> str:
    return f"<p:sp><p:spPr>{fill(rgb)}</p:spPr></p:sp>"


THREE = shape("115CAA") + shape("FCC800") + shape("61B230")


def frame(rid: str, hidden: bool = False) -> str:
    return f"""<p:graphicFrame>
        <p:nvGraphicFramePr><p:cNvPr hidden="{int(hidden)}"/></p:nvGraphicFramePr>
        <p:xfrm><a:off x="700000" y="900000"/><a:ext cx="2500000" cy="1900000"/></p:xfrm>
        <a:graphic><a:graphicData><c:chart r:id="{rid}"/></a:graphicData></a:graphic>
    </p:graphicFrame>"""


def check(
    shapes: str, rels: str = "", parts: dict[str, str] | None = None
) -> list[str]:
    deck = BytesIO()
    with ZipFile(deck, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr(
            "ppt/presentation.xml",
            f"""<p:presentation {NS}>
            <p:sldIdLst><p:sldId id="256"/></p:sldIdLst>
            <p:sldSz cx="12192000" cy="6858000"/></p:presentation>""",
        )
        archive.writestr(
            "ppt/slides/slide1.xml",
            f"""<p:sld {NS}>
            <p:cSld><p:spTree>{shapes}</p:spTree></p:cSld></p:sld>""",
        )
        if rels:
            archive.writestr(
                "ppt/slides/_rels/slide1.xml.rels",
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                f"{rels}</Relationships>",
            )
        for name, data in (parts or {}).items():
            archive.writestr(name, data)
    return validator.validate(deck)


class AccentPaletteTests(unittest.TestCase):
    def test_three_values_allow_repeats_neutrals_red_and_manual_review_colors(self):
        colors = ["115caa", "C7000B", "FFF1EF", "FFFFFF", "000000", "373737", "FF00FF"]
        extra = "".join(shape(rgb) for rgb in colors)
        extra += """<p:sp><p:spPr><a:solidFill>
          <a:srgbClr val="EEF8FE"><a:tint val="50000"/></a:srgbClr>
        </a:solidFill></p:spPr></p:sp>"""
        self.assertEqual(check(THREE + extra), [])

    def test_four_shades_of_one_family_fail_and_list_each_value_once(self):
        shapes = "".join(
            shape(rgb) for rgb in ("EEF8FE", "115CAA", "B6D1E9", "4883bf", "4883BF")
        )
        errors = check(shapes)
        self.assertEqual(len(errors), 1)
        self.assertIn("4 distinct", errors[0])
        self.assertIn("maximum 3", errors[0])
        self.assertTrue(errors[0].endswith("#115CAA, #4883BF, #B6D1E9, #EEF8FE"))

    def test_combines_table_connector_group_and_inherited_text(self):
        shapes = f"""<p:grpSp>{shape("FFF4CB")}
          <p:cxnSp><p:spPr><a:ln>{fill("61B230")}</a:ln></p:spPr></p:cxnSp>
          <p:graphicFrame><a:graphic><a:graphicData><a:tbl><a:tr><a:tc>
            <a:tcPr>{fill("4883BF")}</a:tcPr>
            <a:txBody><a:p><a:pPr><a:defRPr>{fill("115CAA")}</a:defRPr></a:pPr>
              <a:r><a:rPr b="1"/><a:t>value</a:t></a:r></a:p></a:txBody>
          </a:tc></a:tr></a:tbl></a:graphicData></a:graphic></p:graphicFrame></p:grpSp>"""
        self.assertIn("#115CAA, #4883BF, #61B230, #FFF4CB", check(shapes)[0])

    def test_counts_only_effective_text_fills(self):
        text = f"""<p:sp><p:txBody><a:lstStyle>
            <a:lvl1pPr><a:defRPr>{fill("FFEA98")}</a:defRPr></a:lvl1pPr>
            <a:lvl2pPr><a:defRPr>{fill("B6D1E9")}</a:defRPr></a:lvl2pPr>
          </a:lstStyle><a:p><a:pPr lvl="1"><a:defRPr>{fill("7FAAD4")}</a:defRPr></a:pPr>
            <a:r><a:rPr>{fill("115CAA")}</a:rPr><a:t>visible</a:t></a:r>
            <a:r><a:rPr><a:solidFill><a:schemeClr val="accent1"/></a:solidFill></a:rPr>
              <a:t>theme</a:t></a:r>
            <a:r><a:rPr>{fill("EEF8FE")}</a:rPr><a:t> </a:t></a:r>
            <a:endParaRPr>{fill("85C460")}</a:endParaRPr>
          </a:p></p:txBody></p:sp>"""
        self.assertEqual(check(THREE + text), [])
        self.assertIn("#4883BF", check(THREE + text.replace("115CAA", "4883BF"))[0])
        inherited = text.replace(fill("115CAA"), "").replace(fill("7FAAD4"), "")
        self.assertIn("#B6D1E9", check(THREE + inherited)[0])

    def test_excludes_hidden_shapes_groups_images_and_metadata(self):
        hidden = f"""<p:grpSp><p:nvGrpSpPr><p:cNvPr hidden="true"/></p:nvGrpSpPr>
            {shape("FFEA98")}</p:grpSp>
          <p:sp><p:nvSpPr><p:cNvPr hidden="1"/></p:nvSpPr><p:spPr>{fill("EEF8FE")}</p:spPr></p:sp>
          <p:pic><p:blipFill><a:blip r:embed="rPic"><a:duotone>
             <a:srgbClr val="85C460"/></a:duotone></a:blip><a:srcRect l="1000"/>
          </p:blipFill></p:pic><p:extLst>{shape("B6D1E9")}</p:extLst>"""
        self.assertEqual(
            check(THREE + hidden, parts={"ppt/media/original.svg": "#4883BF"}), []
        )

    def test_resolves_only_visible_internal_chart_references(self):
        shapes = THREE + frame("live") + frame("hidden", True) + frame("external")
        rels = f"""<Relationship Type="{CHART_TYPE}" Id="hidden" Target="bad.xml"/>
          <Relationship Type="{CHART_TYPE}" Id="external" Target="bad.xml" TargetMode="External"/>
          <Relationship Type="{CHART_TYPE}" Id="unused" Target="bad.xml"/>"""
        chart = f"""<c:chartSpace {NS}><c:chart><c:plotArea>
          <c:valAx><c:delete val="1"/><c:spPr>{fill("AAD690")}</c:spPr></c:valAx>
          <c:barChart><c:ser><c:spPr>{fill("115CAA")}</c:spPr></c:ser></c:barChart>
        </c:plotArea></c:chart></c:chartSpace>"""
        for target, part in [
            ("../charts/c.xml", "ppt/charts/c.xml"),
            ("/ppt/slides/charts/c.xml", "ppt/slides/charts/c.xml"),
        ]:
            with self.subTest(target=target):
                live = (
                    f'<Relationship Type="{CHART_TYPE}" Id="live" Target="{target}"/>'
                )
                parts = {"ppt/slides/bad.xml": "invalid", part: chart}
                self.assertEqual(check(shapes, rels + live, parts), [])
                parts[part] = chart.replace("115CAA", "85C460")
                self.assertIn(
                    "#115CAA, #61B230, #85C460, #FCC800",
                    check(shapes, rels + live, parts)[0],
                )

    def test_chart_labels_can_have_effective_colors_without_text_runs(self):
        rels = f'<Relationship Type="{CHART_TYPE}" Id="axis" Target="chart.xml"/>'
        chart = f"""<c:chartSpace {NS}><c:chart><c:plotArea>
          <c:lineChart><c:ser><c:marker><c:symbol val="none"/>
            <c:spPr>{fill("FFEA98")}</c:spPr></c:marker></c:ser></c:lineChart>
          <c:catAx><c:tickLblPos val="none"/><c:txPr><a:p><a:pPr>
            <a:defRPr>{fill("FFD431")}</a:defRPr>
          </a:pPr></a:p></c:txPr></c:catAx></c:plotArea></c:chart></c:chartSpace>"""
        shapes = THREE + frame("axis")
        self.assertEqual(check(shapes, rels, {"ppt/slides/chart.xml": chart}), [])
        visible = chart.replace('tickLblPos val="none"', 'tickLblPos val="low"')
        errors = check(shapes, rels, {"ppt/slides/chart.xml": visible})
        self.assertIn("#115CAA, #61B230, #FCC800, #FFD431", errors[0])


if __name__ == "__main__":
    unittest.main()
