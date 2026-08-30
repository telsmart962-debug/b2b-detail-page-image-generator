from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))


def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


final_image = load_module("final_image", "final_image.py")
validator = load_module("validate_package", "validate_package.py")
editorial = load_module("render_editorial_page", "render_editorial_page.py")
workflow_clock = load_module("workflow_clock", "workflow_clock.py")


class FinalDeliveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def create_delivery(self) -> None:
        colors = ["#142D34", "#B8D040", "#1E5F74", "#7A3E2B", "#496A43", "#5A496A"]
        for index, color in enumerate(colors, start=1):
            image = Image.new("RGB", final_image.FINAL_SIZE, color)
            final_image.save_final_png(image, self.root / f"{index:02d}_page.png")

    def test_clean_six_image_delivery_passes(self) -> None:
        self.create_delivery()
        self.assertEqual(validator.validate_delivery(self.root), [])
        self.assertEqual(len(list(self.root.iterdir())), 6)
        self.assertFalse(any(path.name.endswith(".part.png") for path in self.root.iterdir()))

    def test_extra_file_or_subfolder_fails(self) -> None:
        self.create_delivery()
        (self.root / "sources.md").write_text("not for delivery", encoding="utf-8")
        (self.root / "preview").mkdir()
        errors = validator.validate_delivery(self.root)
        self.assertTrue(any("non-final files" in error for error in errors))
        self.assertTrue(any("subdirectories" in error for error in errors))

    def test_duplicate_content_fails(self) -> None:
        self.create_delivery()
        (self.root / "06_page.png").write_bytes((self.root / "01_page.png").read_bytes())
        errors = validator.validate_delivery(self.root)
        self.assertTrue(any("Duplicate image content" in error for error in errors))

    def test_missing_page_and_fake_png_fail(self) -> None:
        self.create_delivery()
        (self.root / "06_page.png").unlink()
        errors = validator.validate_delivery(self.root)
        self.assertTrue(any("exactly 6" in error for error in errors))

        (self.root / "06_page.png").write_text("not an image", encoding="utf-8")
        errors = validator.validate_delivery(self.root)
        self.assertTrue(any("Unreadable image" in error for error in errors))

    def test_file_over_five_million_bytes_fails(self) -> None:
        self.create_delivery()
        path = self.root / "06_page.png"
        with path.open("ab") as handle:
            handle.write(b"0" * (validator.MAX_FILE_BYTES - path.stat().st_size + 1))
        errors = validator.validate_delivery(self.root)
        self.assertTrue(any("exceeds" in error for error in errors))

    def test_final_writer_rejects_wrong_shape_and_extension(self) -> None:
        with self.assertRaises(ValueError):
            final_image.save_final_png(Image.new("RGB", (800, 800)), self.root / "01_page.png")
        with self.assertRaises(ValueError):
            final_image.save_final_png(
                Image.new("RGB", final_image.FINAL_SIZE), self.root / "01_page.jpg"
            )

    def test_failed_size_check_leaves_no_final_or_temporary_file(self) -> None:
        output = self.root / "01_page.png"
        with self.assertRaises(ValueError):
            final_image.save_final_png(
                Image.new("RGB", final_image.FINAL_SIZE, "green"),
                output,
                max_file_bytes=1,
            )
        self.assertFalse(output.exists())
        self.assertEqual(list(self.root.glob("*.part.png")), [])

    def test_default_editorial_spec_renders_a_bounded_desktop_png(self) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        spec = json.loads(
            (repo_root / "references" / "page-spec.example.json").read_text(encoding="utf-8")
        )
        visual = self.root / "visual.png"
        Image.new("RGB", final_image.FINAL_SIZE, "#496A43").save(visual)
        rendered = editorial.render(
            spec,
            visual,
            repo_root / "assets" / "rally-riders-logo-white.jpg",
        )
        output = self.root / "01_editorial.png"
        file_bytes = final_image.save_final_png(rendered, output)
        self.assertLessEqual(file_bytes, final_image.MAX_FILE_BYTES)
        with Image.open(output) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size, final_image.FINAL_SIZE)

    def test_validator_accepts_active_clock_and_rejects_expired_clock(self) -> None:
        self.create_delivery()
        clock = self.root.parent / f"{self.root.name}-workflow-clock.json"
        workflow_clock.start_or_resume_clock(clock)
        with mock.patch.object(
            sys,
            "argv",
            ["validate_package.py", str(self.root), "--workflow-clock", str(clock)],
        ):
            self.assertEqual(validator.main(), 0)

        expired = workflow_clock.new_clock(time.time() - workflow_clock.TOTAL_LIMIT_SECONDS)
        workflow_clock.atomic_json(clock, expired)
        with mock.patch.object(
            sys,
            "argv",
            ["validate_package.py", str(self.root), "--workflow-clock", str(clock)],
        ):
            self.assertEqual(validator.main(), 1)
        clock.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
