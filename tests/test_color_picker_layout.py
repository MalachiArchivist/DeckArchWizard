"""Exercise every editor color picker through its real styled property dialog."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QColorDialog, QDialog, QLineEdit, QPushButton, QScrollArea

from deckarchwizard.editor import Editor, STYLE


class ColorPickerLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        old_style = self.app.style().objectName()
        old_sheet = self.app.styleSheet()
        self.addCleanup(self.app.setStyleSheet, old_sheet)
        self.addCleanup(self.app.setStyle, old_style)
        self.app.setStyle("Fusion")
        self.app.setStyleSheet(STYLE)
        self.editor = Editor()

    def check_dialog(self, action, expected_count):
        def check(dialog):
            # Exercise the scrollable content near a small window's limits,
            # without opening a native picker or waiting for interactive input.
            dialog.resize(430, 320)
            dialog.show()
            self.app.processEvents()
            buttons = [b for b in dialog.findChildren(QPushButton) if b.text() == "Choose…"]
            self.assertEqual(len(buttons), expected_count)
            for button in buttons:
                with self.subTest(index=buttons.index(button)):
                    self.assertGreaterEqual(button.height(), button.sizeHint().height())
                    self.assertGreaterEqual(button.width(), button.sizeHint().width())
                    row = button.parentWidget()
                    entries = row.findChildren(QLineEdit, options=Qt.FindChildOption.FindDirectChildrenOnly)
                    self.assertEqual(len(entries), 1)
                    entry = entries[0]
                    self.assertLess(entry.geometry().right(), button.geometry().left())
                    self.assertGreaterEqual(entry.height(), entry.minimumSizeHint().height())
                    with patch.object(QColorDialog, "getColor", return_value=QColor("#245a8c")) as picker:
                        button.click()
                        picker.assert_called_once()
                    self.assertEqual(entry.text(), "#245a8c")
                    with patch.object(QColorDialog, "getColor", return_value=QColor()):
                        button.click()
                    self.assertEqual(entry.text(), "#245a8c")
            dialog.hide()
            return QDialog.DialogCode.Accepted

        with patch.object(QDialog, "exec", check):
            action()

    def test_front_and_back_background_color_controls(self):
        self.editor.resize(1100, 460)
        self.editor.show()
        self.app.processEvents()
        sidebar = self.editor.findChild(QScrollArea)
        self.assertGreater(sidebar.verticalScrollBar().maximum(), 0)
        background = next(button for button in sidebar.findChildren(QPushButton)
                          if button.text() == "Background Colors…")
        sidebar.ensureWidgetVisible(background)
        self.assertTrue(background.isVisibleTo(sidebar.viewport()))
        for side in ("front", "back"):
            with self.subTest(side=side):
                self.editor.side_picker.setCurrentText(side.title())
                self.check_dialog(background.click, 2)
                self.assertEqual(self.editor.background_layer()["fill"], "#245a8c")
                self.assertEqual(self.editor.background_layer()["gradient"], "#245a8c")

    def test_element_color_controls(self):
        self.editor.selection = next(item["id"] for item in self.editor.items if not item["locked"])
        self.check_dialog(self.editor.edit_element, 4)
        for key in ("fill", "stroke", "color", "gradient"):
            self.assertEqual(self.editor.selected[key], "#245a8c")
