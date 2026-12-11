import os
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from deckarchwizard.branding import app_icon
from deckarchwizard.editor import Editor


class BrandingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_editor_and_icon_sizes(self):
        icon = app_icon()
        self.assertFalse(icon.isNull())
        for size in (16, 24, 32, 48, 64, 128, 256):
            self.assertFalse(icon.pixmap(size, size).isNull())
        editor = Editor()
        self.addCleanup(editor.close)
        self.assertFalse(editor.windowIcon().isNull())
