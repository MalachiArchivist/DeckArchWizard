"""Verify the editor's save, reopen, and export actions together."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from deckarchwizard.editor import Editor


class ReleaseWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_save_reopen_and_export_card_with_embedded_artwork(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "disposable.png"
            Image.new("RGB", (10, 10), "#39a896").save(source)
            editor = Editor()
            with patch.object(Editor, "error", side_effect=AssertionError) as errors:
                editor.add_card()
                card_id = editor.card["id"]
                editor.set_background("#165277", "#cfe0ff")
                editor.selection = next(l["id"] for l in editor.items if l["kind"] == "Image")
                with patch.object(QFileDialog, "getOpenFileName", return_value=(str(source), "")):
                    editor.add_image()
                project = folder / "Card project"
                with patch.object(QFileDialog, "getSaveFileName", return_value=(str(project), "")):
                    self.assertTrue(editor.save())
                source.unlink()

                reopened = Editor()
                with patch.object(QFileDialog, "getOpenFileName",
                                  return_value=(str(project.with_suffix(".deckarch")), "")):
                    reopened.open()
                self.assertEqual(reopened.data, editor.data)
                reopened.card_id = card_id
                self.assertEqual(reopened.background_layer()["gradient"], "#cfe0ff")
                image_name = folder / "Final card"
                with (
                    patch("deckarchwizard.editor.form",
                          return_value={"side": "front", "finish": "digital", "bleed": False}),
                    patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes),
                    patch.object(QFileDialog, "getSaveFileName", return_value=(str(image_name), "")),
                ):
                    reopened.export()
                with Image.open(image_name.with_suffix(".png")) as image:
                    self.assertEqual(image.size, (750, 1050))
                    self.assertEqual(image.getpixel((375, 380))[:3], (57, 168, 150))

                pdf_name = folder / "Print card"
                with (
                    patch("deckarchwizard.editor.form", return_value={
                          "scope": "card", "paper": "US Letter", "sides": "long",
                          "finish": "digital", "bleed": True, "marks": True}),
                    patch.object(QFileDialog, "getSaveFileName", return_value=(str(pdf_name), "")),
                ):
                    reopened.print_cards()
                self.assertTrue(pdf_name.with_suffix(".pdf").read_bytes().startswith(b"%PDF-"))
                errors.assert_not_called()
                reopened.close()
                editor.close()
