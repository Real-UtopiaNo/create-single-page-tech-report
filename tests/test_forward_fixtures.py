"""Exercise the offline preflight on private copies, without rendering a slide."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1] / "forward-tests"
spec = importlib.util.spec_from_file_location("fixtures", ROOT / "check_fixtures.py")
assert spec and spec.loader
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


class ForwardFixtureTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifest = self.root / "cases.json"
        shutil.copyfile(ROOT / "cases.json", self.manifest)
        override = patch.object(fixtures, "ROOT", self.root)
        override.start()
        self.addCleanup(override.stop)
        self.cases = fixtures.load_cases()

    def copy_case(self, case_id):
        shutil.copytree(ROOT / case_id, self.root / case_id)
        return self.root / case_id / "sources" / case_id / "final"

    def test_six_original_inputs(self):
        self.assertEqual(list(self.cases), ["padoc", "openmle", "xpeng", "dflash", "flashattention-4", "skillsbench"])
        for key, case in self.cases.items():
            with self.subTest(case=key):
                self.copy_case(key)
                fixtures.check_case(key, case)

    def test_manifest_rejects_missing_duplicate_and_wrong_path(self):
        cases = list(self.cases.values())
        for entries in (cases[:-1], cases + cases[:1], [dict(cases[0], text="../input.txt"), *cases[1:]]):
            self.manifest.write_text(json.dumps({"schema_version": 1, "cases": entries}), encoding="utf-8")
            with self.assertRaises(ValueError):
                fixtures.load_cases()

    def test_prompt_must_point_at_its_own_case(self):
        self.copy_case("xpeng")
        shutil.copyfile(ROOT / "padoc" / "prompt.md", self.root / "xpeng" / "prompt.md")
        with self.assertRaisesRegex(ValueError, "prompt.md"):
            fixtures.check_case("xpeng", self.cases["xpeng"])

    def test_rejects_extra_answer_and_tampered_article(self):
        final = self.copy_case("openmle")
        path = final / "新闻4.txt"
        with path.open("ab") as fp:
            fp.write(b"extra")
        with self.assertRaisesRegex(ValueError, "fixture_sha256"):
            fixtures.check_case("openmle", self.cases["openmle"])
        (final / "answer.pptx").touch()
        with self.assertRaisesRegex(ValueError, "expected only"):
            fixtures.check_case("openmle", self.cases["openmle"])

    def test_rejects_broken_reference_lfs_pointer_and_damaged_png(self):
        final = self.copy_case("dflash")
        case = self.cases["dflash"]
        xml = final / "dflash.xml"
        original = xml.read_bytes()
        xml.write_bytes(original.replace(b'docling-image="', b'docling-image="broken-', 1))
        with self.assertRaisesRegex(ValueError, "invalid body visual reference"):
            fixtures.check_case("dflash", case)
        xml.write_bytes(original)
        image = final / "images" / "picture_001.png"
        image.write_bytes(b"version https://git-lfs.github.com/spec/v1\n")
        with self.assertRaisesRegex(ValueError, "git lfs pull"):
            fixtures.check_case("dflash", case)
        image.write_bytes(fixtures.PNG_SIGNATURE + b"wrong contents")
        with self.assertRaisesRegex(ValueError, "fixture_sha256"):
            fixtures.check_case("dflash", case)
