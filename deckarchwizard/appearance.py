"""App-only theme palettes and per-user workspace defaults."""
from dataclasses import dataclass
from string import Template

from PySide6.QtCore import QSettings

THEME_CHOICES = {"Studio Gold": "studio", "Midnight Blue": "midnight", "Paper": "paper"}
_THEME_IDS = tuple(THEME_CHOICES.values())
_COLORS = {
    "window": ('#18171d', '#151c26', '#f3eee5'),
    "text": ('#f0eaf1', '#e7f0fb', '#2b252b'),
    "workspace": ('#100f15', '#101720', '#e6ddd3'),
    "panel": ('#1d1b24', '#1b2634', '#fbf6ed'),
    "inset": ('#17151d', '#121c27', '#ebe4d8'),
    "mark_border": ('#877895', '#7494af', '#786074'),
    "accent": ('#e1bb7c', '#86c6e9', '#6c3b63'),
    "accent_edge": ('#f1d2a0', '#a9d9f4', '#91718b'),
    "emphasis": ('#ffdd9c', '#bce9fe', '#703563'),
    "disabled_surface": ('#27232e', '#263340', '#e2d8cc'),
    "disabled_border": ('#544a60', '#445c73', '#a99ba0'),
    "toolbar": ('#19171f', '#17212d', '#f3eadf'),
    "scroll_thumb": ('#655472', '#56728b', '#9f839a'),
    "brand": ('#f4ede2', '#f0f6fd', '#382935'),
    "accent_text": ('#d8b67c', '#a0d7f4', '#714063'),
    "section": ('#c9bed4', '#bfd6ea', '#624d62'),
    "header": ('#211d29', '#203044', '#f6eadd'),
    "header_border": ('#453852', '#455d77', '#c4a9b4'),
    "header_text": ('#f4edf5', '#f0f7fe', '#392a38'),
    "summary_border": ('#40374a', '#3b536a', '#bbadb2'),
    "toolbar_border": ('#3c3446', '#394d61', '#c9b6b0'),
    "control": ('#292530', '#27374a', '#fffaf3'),
    "control_border": ('#51475a', '#526c86', '#b69fa9'),
    "hover": ('#3b3045', '#334c65', '#efe0e5'),
    "hover_border": ('#a08ab3', '#80aecb', '#98668b'),
    "focus": ('#ebc788', '#a2dffb', '#7a396e'),
    "disabled_text": ('#9e94aa', '#9aadc1', '#756b75'),
    "accent_ink": ('#1b1420', '#112331', '#fff9f7'),
    "accent_hover": ('#f2d6a7', '#aee0f5', '#835077'),
    "accent_focus": ('#fff1d5', '#dbf6ff', '#522848'),
    "tab": ('#24202e', '#1f2c3d', '#f8efe5'),
    "tab_ink": ('#d4c8de', '#c9deee', '#5b4659'),
    "tab_border": ('#544861', '#55708a', '#b39ba7'),
    "tab_active_ink": ('#f8e4ba', '#def6ff', '#502b4b'),
    "tab_active": ('#3c2e45', '#2e536d', '#e9d7e2'),
    "tab_active_border": ('#c7a674', '#8bc7e7', '#926081'),
    "tab_hover": ('#46364e', '#365875', '#eddae2'),
    "list": ('#15131b', '#13202c', '#fffbf5'),
    "list_border": ('#453a50', '#435b73', '#c4b0b7'),
    "selected": ('#49365a', '#385875', '#e7cfe0'),
    "selected_ink": ('#fff1df', '#eff8ff', '#492843'),
    "splitter": ('#3d3348', '#3a536a', '#c5b1bb'),
    "status": ('#17151c', '#15202d', '#eee3d8'),
    "status_ink": ('#c5bacd', '#bfcee0', '#624c60'),
    "stage_center": ('#302538', '#263f57', '#e0cbbb'),
    "stage_edge": ('#121017', '#0d1722', '#c6ac9f'),
    "stage_trim": ('#806745', '#507792', '#94637b'),
}

_CSS = Template("""
QWidget { background: $window; color: $text; font-family: 'Segoe UI'; font-size: 13px; }
QWidget#studioWorkspace { background: $workspace; }
QWidget#collectionContent, QWidget#inspectorPanel, QScrollArea#collectionPanel {
    background: $panel;
}
QLabel, QCheckBox { background: transparent; }
QCheckBox { spacing: 6px; }
QCheckBox::indicator {
    width: 12px; height: 12px; border-radius: 3px;
    background: $inset; border: 1px solid $mark_border;
}
QCheckBox::indicator:checked { background: $accent; border: 1px solid $accent_edge; }
QCheckBox::indicator:hover, QCheckBox:focus::indicator { border-color: $emphasis; }
QCheckBox::indicator:disabled { background: $disabled_surface; border-color: $disabled_border; }
QScrollBar:vertical { background: $toolbar; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: $scroll_thumb; min-height: 24px; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
QLabel#studioBrand { color: $brand; font-size: 22px; font-weight: 700; padding-top: 3px; }
QLabel#studioEdition { color: $accent_text; font-size: 11px; font-weight: 700; padding-bottom: 8px; }
QLabel[section="true"] { color: $section; font-weight: 700; padding-top: 7px; }
QWidget#studioHeader { background: $header; border: 1px solid $header_border; border-radius: 9px; }
QLabel#studioCardTitle { color: $header_text; font-size: 15px; font-weight: 700; }
QLabel#studioMode { color: $accent_text; font-size: 11px; font-weight: 700; }
QLabel#selectionSummary { background: $inset; border: 1px solid $summary_border; border-radius: 6px; padding: 8px; }
QToolBar#projectToolbar { background: $toolbar; border-bottom: 1px solid $toolbar_border;
    spacing: 6px; padding: 7px 10px; }
QToolButton, QPushButton, QComboBox, QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox {
    background: $control; border: 1px solid $control_border; border-radius: 5px; padding: 5px 8px;
}
QPushButton:hover, QToolButton:hover { background: $hover; border-color: $hover_border; }
QPushButton:focus, QToolButton:focus, QLineEdit:focus, QComboBox:focus {
    border-color: $focus;
}
QPushButton:disabled, QToolButton:disabled, QComboBox:disabled { color: $disabled_text; }
QToolButton#studioExport {
    color: $accent_ink; background: $accent; border: 1px solid $accent_edge;
    padding: 6px 10px; font-weight: 700;
}
QToolButton#studioExport:hover, QToolButton#studioExport:focus {
    background: $accent_hover; border-color: $accent_focus;
}
QTabBar#cardFaces::tab {
    background: $tab; color: $tab_ink; border: 1px solid $tab_border;
    border-radius: 5px; padding: 5px 9px; margin-right: 3px;
}
QTabBar#cardFaces::tab:selected {
    color: $tab_active_ink; background: $tab_active; border-color: $tab_active_border; font-weight: 700;
}
QTabBar#cardFaces::tab:hover { background: $tab_hover; }
QTabBar#cardFaces:focus::tab:selected { border-color: $emphasis; }
QListWidget { background: $list; border: 1px solid $list_border; border-radius: 6px; }
QListWidget::item { padding: 6px; }
QListWidget::item:selected { background: $selected; color: $selected_ink; }
QSplitter::handle { background: $splitter; width: 2px; }
QStatusBar { background: $status; color: $status_ink; }
/* Studio surfaces: preserve palette roles across all three themes. */
QWidget#studioHeader { border: 0; border-bottom: 1px solid $header_border; border-radius: 0; }
QLabel#studioBrand { font-size: 20px; letter-spacing: 0; }
QLabel[section="true"] { font-size: 11px; padding-top: 13px; padding-bottom: 3px; color: $accent_text; }
QWidget#collectionContent QPushButton, QWidget#inspectorPanel QPushButton {
    text-align: left; background: transparent; border: 1px solid transparent;
    border-radius: 6px; padding: 7px 9px;
}
QWidget#collectionContent QPushButton:hover, QWidget#inspectorPanel QPushButton:hover {
    background: $hover; border-color: $hover_border;
}
QWidget#collectionContent QPushButton:focus, QWidget#inspectorPanel QPushButton:focus {
    border-color: $focus;
}
QWidget#collectionContent QPushButton:disabled, QWidget#inspectorPanel QPushButton:disabled {
    color: $disabled_text;
}
QToolBar#projectToolbar QToolButton { background: transparent; border-color: transparent; padding: 7px 9px; }
QToolBar#projectToolbar QToolButton:hover { background: $hover; border-color: $hover_border; }
QToolBar#projectToolbar QToolButton:focus { border-color: $focus; }
QListWidget { border: 0; border-radius: 5px; }
QListWidget::item { padding: 8px; border-bottom: 1px solid $list_border; }
QListWidget::item:hover:!selected { background: $hover; }
QLabel#selectionSummary { border: 0; padding: 11px; }
QSplitter::handle { width: 3px; }
QPushButton#studioPrimary { background: $accent; color: $accent_ink; font-weight: 700; border: 1px solid $accent_edge; }
QPushButton#studioPrimary:hover, QPushButton#studioPrimary:focus { background: $accent_hover; border-color: $accent_focus; }
QPushButton#studioPrimary:disabled { background: $disabled_surface; color: $disabled_text; border-color: $disabled_border; }


/* Tactile studio controls: preserve existing palette and keyboard states. */
QPushButton, QToolButton,
QWidget#collectionContent QPushButton, QWidget#inspectorPanel QPushButton,
QToolBar#projectToolbar QToolButton {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 $hover,stop:1 $control);
    border: 1px solid $control_border; border-bottom: 2px solid $hover_border;
    border-radius: 10px; padding: 6px 9px;
}
QPushButton:hover, QToolButton:hover,
QWidget#collectionContent QPushButton:hover, QWidget#inspectorPanel QPushButton:hover,
QToolBar#projectToolbar QToolButton:hover {
    background: $hover; border-color: $hover_border;
}
QPushButton:pressed, QToolButton:pressed,
QWidget#collectionContent QPushButton:pressed, QWidget#inspectorPanel QPushButton:pressed,
QToolBar#projectToolbar QToolButton:pressed {
    background: $inset; border: 1px solid $hover_border; border-top: 2px solid $hover_border;
}
QPushButton:focus, QToolButton:focus,
QWidget#collectionContent QPushButton:focus, QWidget#inspectorPanel QPushButton:focus,
QToolBar#projectToolbar QToolButton:focus { border-color: $focus; }
QPushButton:disabled, QToolButton:disabled,
QWidget#collectionContent QPushButton:disabled, QWidget#inspectorPanel QPushButton:disabled,
QToolBar#projectToolbar QToolButton:disabled {
    background: $disabled_surface; border: 1px solid $disabled_border; color: $disabled_text;
}
QPushButton#studioPrimary, QToolButton#studioExport {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 $accent_hover,stop:1 $accent);
    color: $accent_ink; border: 1px solid $accent_edge; border-bottom: 2px solid $hover_border;
    border-radius: 10px; font-weight: 700;
}
QPushButton#studioPrimary:hover, QToolButton#studioExport:hover { background: $accent_hover; border-color: $accent_focus; }
QPushButton#studioPrimary:pressed, QToolButton#studioExport:pressed { background: $accent; border-top: 2px solid $hover_border; }
QPushButton#studioPrimary:focus, QToolButton#studioExport:focus { border-color: $accent_focus; }
QPushButton#studioPrimary:disabled, QToolButton#studioExport:disabled { background: $disabled_surface; color: $disabled_text; border: 1px solid $disabled_border; }
QTabBar#cardFaces::tab { border-radius: 9px; }
QComboBox, QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox { border-radius: 7px; }

""")


@dataclass(frozen=True)
class Appearance:
    stylesheet: str
    stage_center: str
    stage_edge: str
    stage_trim: str


def _appearance(index):
    tokens = {role: colors[index] for role, colors in _COLORS.items()}
    return Appearance(_CSS.substitute(tokens), tokens["stage_center"],
                      tokens["stage_edge"], tokens["stage_trim"])


APPEARANCES = {key: _appearance(index) for index, key in enumerate(_THEME_IDS)}
STYLE = APPEARANCES["studio"].stylesheet


@dataclass(frozen=True)
class Preferences:
    theme: str = "studio"
    grid: bool = False
    snap: bool = False

    @classmethod
    def read(cls, settings):
        if settings is None:
            return cls()
        theme = settings.value("appearance/theme", "studio", type=str)
        return cls(theme if theme in APPEARANCES else "studio",
                   settings.value("workspace/grid", False, type=bool),
                   settings.value("workspace/snap", False, type=bool))

    def write(self, settings):
        settings.setValue("appearance/theme", self.theme)
        settings.setValue("workspace/grid", self.grid)
        settings.setValue("workspace/snap", self.snap)
        settings.sync()
        return settings.status() == QSettings.Status.NoError


def user_settings():
    return QSettings("ArchWizard", "DeckArchWizard")
