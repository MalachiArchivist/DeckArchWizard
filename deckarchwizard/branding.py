"""ArchWizard Suite application identity, independent of workspace theme."""
from pathlib import Path
from PySide6.QtGui import QIcon


def app_icon():
    return QIcon(str(Path(__file__).with_name("deck.ico")))
