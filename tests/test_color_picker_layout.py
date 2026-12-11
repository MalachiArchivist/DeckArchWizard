"""Exercise every editor color picker through its real styled property dialog."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QApplication, QColorDialog, QDialog, QFileDialog,
                               QInputDialog, QLineEdit, QPushButton, QScrollArea, QTabWidget)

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
        background = self.editor.background_button
        self.assertTrue(background.isVisibleTo(self.editor))
        position = background.mapTo(self.editor, QPoint())
        self.assertTrue(self.editor.rect().contains(QRect(position, background.size())))
        for index, side in enumerate(("front", "back")):
            with self.subTest(side=side):
                self.editor.side_picker.setCurrentIndex(index)
                self.assertEqual(self.editor.side, side)
                self.check_dialog(background.click, 2)
                self.assertEqual(self.editor.background_layer()["fill"], "#245a8c")
                self.assertEqual(self.editor.background_layer()["gradient"], "#245a8c")

    def test_cards_and_elements_controls_are_reachable_in_a_short_window(self):
        self.editor.resize(1100, 460)
        self.editor.show()
        sidebar = self.editor.findChild(QScrollArea, "collectionPanel")
        tabs = sidebar.findChild(QTabWidget, "studioTools")
        self.assertEqual([tabs.tabText(i) for i in range(tabs.count())], ["Cards", "Elements"])
        actions = ((0, "Save Layout as Template", QInputDialog, "getText", ("", False)),
                   (1, "Import Image", QFileDialog, "getOpenFileName", ("", "")))
        for index, label, dialog, method, cancel in actions:
            with self.subTest(tab=tabs.tabText(index)):
                tabs.setCurrentIndex(index)
                self.app.processEvents()
                control = next(button for button in tabs.currentWidget().findChildren(QPushButton)
                               if button.text() == label)
                viewport = sidebar.viewport()
                # Scroll to the actual click point. Some styles include focus
                # or border pixels just outside the viewport at the edge.
                position = control.mapTo(sidebar.widget(), control.rect().center())
                sidebar.ensureVisible(position.x(), position.y(), 12, 12)
                self.app.processEvents()
                point = control.mapTo(self.editor, control.rect().center())
                self.assertTrue(control.isVisibleTo(viewport))
                self.assertTrue(viewport.rect().contains(viewport.mapFrom(self.editor, point)))
                self.assertIs(self.editor.childAt(point), control)
                # Route the click through the window so a clipped/covered
                # button cannot pass just because QWidget.click() was called.
                with patch.object(dialog, method, return_value=cancel) as opened:
                    QTest.mouseClick(self.editor.windowHandle(), Qt.MouseButton.LeftButton, pos=point)
                    opened.assert_called_once()

    def test_studio_actions_are_visible_and_keyboard_face_switch_is_read_only(self):
        self.editor.resize(960, 620)
        self.editor.show()
        self.app.processEvents()
        tabs = self.editor.side_picker
        snapshot = self.editor.data
        with patch.object(self.editor, "refresh", wraps=self.editor.refresh) as refresh:
            tabs.setFocus()
            QTest.keyClick(tabs, Qt.Key.Key_Right)
            self.assertEqual(tabs.currentIndex(), 1)
            self.assertEqual(self.editor.side, "back")
            refresh.assert_called_once()
        self.assertIs(self.editor.data, snapshot)
        self.assertEqual(self.editor.data, self.editor.saved)
        self.assertFalse(self.editor.undo_states)
        self.assertIn("back", self.editor.background_button.toolTip())
        self.assertIn("Scientific Reference", self.editor.workspace_card.text())
        self.assertTrue(self.editor.export_button.isVisibleTo(self.editor))
        self.assertIs(self.editor.export_button.defaultAction(), self.editor.export_action)
        self.assertEqual(self.editor.export_action.shortcut().toString(), "Ctrl+E")
        self.editor.change_surface("Front")
        self.assertEqual(tabs.currentIndex(), 0)

    def test_element_color_controls(self):
        self.editor.selection = next(item["id"] for item in self.editor.items if not item["locked"])
        self.check_dialog(self.editor.edit_element, 4)
        for key in ("fill", "stroke", "color", "gradient"):
            self.assertEqual(self.editor.selected[key], "#245a8c")
