"""Validate the native print handoff without touching a physical printer."""
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QAction, QPageLayout, QPageSize
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import QApplication, QFileDialog, QDialog

from deckarchwizard.editor import Editor
from deckarchwizard.printing import back_slot, print_with_dialog


class NativePrintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.editor = Editor()
        self.addCleanup(self.editor.close)
        self.options = dict(paper="US Letter", sides="front", finish="digital",
                            bleed=True, marks=True)

    def test_cancel_never_draws_or_opens_save_dialog(self):
        with (patch("deckarchwizard.editor.form", return_value={"scope": "card", **self.options}),
              patch("deckarchwizard.printing.QPrintDialog", wraps=QPrintDialog) as factory,
              patch.object(QPrintDialog, "exec", return_value=QDialog.DialogCode.Rejected) as ask,
              patch("deckarchwizard.printing.draw_sheets") as draw,
              patch.object(QFileDialog, "getSaveFileName") as save):
            factory.PrintDialogOption = QPrintDialog.PrintDialogOption
            action = next(action for action in self.editor.findChildren(QAction)
                          if action.shortcut().toString() == "Ctrl+P")
            self.assertEqual(action.text(), "Print…")
            action.trigger()
        ask.assert_called_once()
        factory.assert_called_once()
        self.assertIsInstance(factory.call_args.args[0], QPrinter)
        draw.assert_not_called()
        save.assert_not_called()

    def test_accept_renders_at_selected_paper_size_without_a_physical_job(self):
        with tempfile.TemporaryDirectory() as temp:
            result = Path(temp) / "print-engine.pdf"

            def accept(dialog):
                printer = dialog.printer()
                printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
                printer.setOutputFileName(str(result))
                printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
                printer.setPageOrientation(QPageLayout.Orientation.Landscape)
                return QDialog.DialogCode.Accepted

            with patch.object(QPrintDialog, "exec", accept):
                accepted = print_with_dialog(self.editor, self.editor.data, [self.editor.card],
                                             **self.options)
            self.assertTrue(accepted)
            pdf = result.read_bytes()
            self.assertTrue(pdf.startswith(b"%PDF-"))
            size = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", pdf)
            self.assertIsNotNone(size)
            width, height = (float(match) for match in size.groups())
            self.assertAlmostEqual(width, 842, delta=2)
            self.assertAlmostEqual(height, 595, delta=2)

    def test_page_range_and_mismatched_duplex_never_draw(self):
        for duplex, selected_range, expected in (
            (False, QPrintDialog.PrintRange.PageRange, "All pages"),
            (True, QPrintDialog.PrintRange.AllPages, "double-sided"),
        ):
            with self.subTest(duplex=duplex):
                def accept(dialog):
                    printer = dialog.printer()
                    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
                    printer.setDuplex(QPrinter.DuplexMode.DuplexNone)
                    dialog.setPrintRange(selected_range)
                    return QDialog.DialogCode.Accepted

                with (patch.object(QPrintDialog, "exec", accept),
                      patch("deckarchwizard.printing.draw_sheets") as draw):
                    with self.assertRaisesRegex(ValueError, expected):
                        print_with_dialog(self.editor, self.editor.data, [self.editor.card],
                                          **dict(self.options, sides="long" if duplex else "front"))
                    draw.assert_not_called()

    def test_reverse_order_does_not_silently_unpair_duplex_sheets(self):
        class SimulatedDuplexPrinter(QPrinter):
            def duplex(self):
                return QPrinter.DuplexMode.DuplexLongSide

            def pageOrder(self):
                return QPrinter.PageOrder.LastPageFirst

        with (patch("deckarchwizard.printing.QPrinter", SimulatedDuplexPrinter),
              patch.object(QPrintDialog, "exec", return_value=QDialog.DialogCode.Accepted),
              patch("deckarchwizard.printing.draw_sheets") as draw):
            with self.assertRaisesRegex(ValueError, "reverse page order"):
                print_with_dialog(self.editor, self.editor.data, [self.editor.card],
                                  **dict(self.options, sides="long"))
            draw.assert_not_called()

    def test_duplex_flip_follows_page_orientation(self):
        self.assertEqual(back_slot(20, 25, 210, 297, 63, 89, "long"), (127, 25))
        self.assertEqual(back_slot(20, 25, 210, 297, 63, 89, "short"), (20, 183))
        self.assertEqual(back_slot(20, 25, 297, 210, 63, 89, "long"), (20, 96))
        self.assertEqual(back_slot(20, 25, 297, 210, 63, 89, "short"), (214, 25))
