"""Test the real settings dialog and isolate per-user settings from projects."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QDialog

from deckarchwizard.appearance import APPEARANCES, Preferences
from deckarchwizard.editor import Editor
from deckarchwizard.render import export_png


class PreferencesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.editor = Editor(self.settings())
        self.addCleanup(self.editor.deleteLater)

    def settings(self):
        return QSettings(str(self.folder / "preferences.ini"), QSettings.Format.IniFormat)

    def run_settings(self, theme, grid, snap, accepted=True):
        def choose(dialog):
            self.assertIn("Settings", dialog.windowTitle())
            selector = dialog.findChild(QComboBox)
            self.assertEqual(selector.count(), 3)
            selector.setCurrentIndex(selector.findData(theme))
            checks = dialog.findChildren(QCheckBox)
            checks[0].setChecked(grid)
            checks[1].setChecked(snap)
            return QDialog.DialogCode.Accepted if accepted else QDialog.DialogCode.Rejected

        with patch.object(QDialog, "exec", choose):
            self.editor.settings_action.trigger()

    def test_settings_save_and_reopen_without_changing_the_project_or_export(self):
        before, after = self.folder / "before.png", self.folder / "after.png"
        editor = self.editor
        export_png(before, editor.data, editor.card, editor.definition, "front")
        self.run_settings("paper", True, True)
        self.assertEqual(editor.preferences, Preferences("paper", True, True))
        self.assertEqual(editor.appearance, APPEARANCES["paper"])
        self.assertTrue(editor.grid and editor.snap)
        self.assertTrue(editor.workspace_checks["grid"].isChecked())
        self.assertFalse(editor.undo_states)
        self.assertEqual(editor.data, editor.saved)
        export_png(after, editor.data, editor.card, editor.definition, "front")
        self.assertEqual(before.read_bytes(), after.read_bytes())
        reopened = Editor(self.settings())
        self.addCleanup(reopened.deleteLater)
        self.assertEqual(reopened.preferences, editor.preferences)
        self.assertTrue(reopened.grid and reopened.snap)

    def test_cancel_leaves_settings_and_session_state_untouched(self):
        self.editor.workspace_checks["snap"].click()
        self.run_settings("midnight", True, False, accepted=False)
        self.assertEqual(Preferences.read(self.settings()), Preferences())
        self.assertTrue(self.editor.snap)
        self.assertIs(self.editor.appearance, APPEARANCES["studio"])
        self.run_settings("midnight", False, False)
        self.assertIs(self.editor.appearance, APPEARANCES["midnight"])
        self.assertTrue(self.editor.snap)

    def test_unknown_persisted_theme_is_safe(self):
        settings = self.settings()
        settings.setValue("appearance/theme", "custom stylesheet")
        settings.sync()
        self.assertEqual(Preferences.read(self.settings()).theme, "studio")


if __name__ == "__main__":
    unittest.main()
