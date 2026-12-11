"""Property dialogs shared by the editor."""
import json

from PySide6.QtGui import QColor, QFont

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                              QDoubleSpinBox, QFormLayout, QLineEdit, QPlainTextEdit,
                              QSpinBox, QVBoxLayout, QLabel, QPushButton, QFileDialog, QMessageBox, QHBoxLayout, QColorDialog, QFontComboBox, QScrollArea, QWidget)


def form(parent, title, specifications):
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    layout = QVBoxLayout(dialog)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    content = QWidget()
    fields = QFormLayout(content)
    scroll.setWidget(content)
    layout.addWidget(scroll)
    dialog.resize(560, min(700, parent.screen().availableGeometry().height() - 100))
    readers = {}
    for key, label, value, options in specifications:
        if isinstance(options, dict):
            widget = QComboBox()
            for name, stored_value in options.items():
                widget.addItem(name, stored_value)
            widget.setCurrentIndex(max(0, widget.findData(value)))
            read = widget.currentData
        elif key in ("fill", "stroke", "color", "gradient"):
            # A QLabel reports its text height, not its child controls’ height.
            widget = QWidget()
            row = QHBoxLayout(widget)
            row.setContentsMargins(0, 0, 0, 0)
            entry = QLineEdit(value)
            choose = QPushButton("Choose…")
            def pick_color(checked=False, entry=entry):
                initial = QColor(entry.text())
                selected = QColorDialog.getColor(initial if initial.isValid() else QColor("white"), dialog)
                if selected.isValid():
                    entry.setText(selected.name())
            choose.clicked.connect(pick_color)
            row.addWidget(entry)
            row.addWidget(choose)
            read = entry.text
        elif key == "font":
            widget = QFontComboBox()
            widget.setCurrentFont(QFont(value))
            read = lambda widget=widget: widget.currentFont().family()
        elif isinstance(value, bool):
            widget = QCheckBox()
            widget.setChecked(value)
            read = widget.isChecked
        elif isinstance(options, tuple):
            widget = QSpinBox() if isinstance(value, int) and options[2] == 0 else QDoubleSpinBox()
            if isinstance(widget, QDoubleSpinBox):
                widget.setDecimals(options[2])
            widget.setRange(*options[:2])
            widget.setValue(value)
            read = widget.value
        elif options == "multiline":
            widget = QPlainTextEdit(str(value))
            widget.setFixedHeight(95)
            read = widget.toPlainText
        else:
            widget = QLineEdit(str(value))
            read = widget.text
        fields.addRow(label, widget)
        readers[key] = read
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    if dialog.exec():
        return {key: read() for key, read in readers.items()}
    return None


def preferences_dialog(parent, current):
    """Return a new set of app preferences only when the user accepts."""
    from .appearance import Preferences, THEME_CHOICES

    dialog = QDialog(parent)
    dialog.setWindowTitle("DeckArchWizard Settings")
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Appearance and workspace defaults"))
    hint = QLabel("Themes change the editor, not your cards or exports.")
    hint.setWordWrap(True)
    layout.addWidget(hint)
    fields = QFormLayout()
    theme = QComboBox()
    theme.setAccessibleName("App theme")
    for label, identifier in THEME_CHOICES.items():
        theme.addItem(label, identifier)
    theme.setCurrentIndex(theme.findData(current.theme))
    fields.addRow("App theme", theme)
    grid = QCheckBox("Show grid and safe zone by default")
    grid.setChecked(current.grid)
    fields.addRow(grid)
    snap = QCheckBox("Snap to grid by default")
    snap.setChecked(current.snap)
    fields.addRow(snap)
    layout.addLayout(fields)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        return Preferences(theme.currentData(), grid.isChecked(), snap.isChecked())
    return None


def image_choices(data):
    choices = {"No image": ""}
    choices.update((f'{asset["name"]} [{key[:8]}]', key) for key, asset in data["assets"].items())
    return choices


def typed_value(kind, value):
    if kind == "number":
        return float(value) if str(value).strip() else ""
    return value


def external_ids(value):
    identifiers = json.loads(value)
    if not isinstance(identifiers, dict) or any(not isinstance(v, str) for v in identifiers.values()):
        raise ValueError("External identifiers must be a JSON object with text values.")
    return identifiers


def create_element_dialog(parent, kind, definitions, data):
    """Collect element settings without mutating the project."""
    dialog = QDialog(parent)
    dialog.setWindowTitle("Create " + kind)
    dialog.setMinimumWidth(420)
    outer = QVBoxLayout(dialog)
    hint = QLabel("Choose content and its information source before placing the element.")
    hint.setWordWrap(True)
    outer.addWidget(hint)
    rows = QFormLayout()
    outer.addLayout(rows)
    decorative = kind in ("Shape", "Border", "Frame", "Background", "Divider", "Card code")
    image = kind in ("Image", "Icon")
    default_kind = ("image" if image else "number" if kind in ("Statistic", "Stat bar")
                    else "key-value" if kind == "Key-value"
                    else "multiline" if kind in ("Description", "Table", "Repeating") else "text")
    mode = QComboBox()
    mode.addItem("Independent element", "static")
    mode.addItem("Create reusable field", "new")
    for definition in definitions:
        if (definition["kind"] == "image") == image and (
                kind != "Stat bar" or definition["kind"] == "number"):
            mode.addItem("Use: " + definition["name"] + " [" + definition["id"][:8] + "]",
                         definition["id"])
    mode.setCurrentIndex(1 if kind in ("Statistic", "Stat bar", "Key-value") else 0)
    name = QLineEdit(kind)
    field_kind = QComboBox()
    for value in (("image",) if image else ("number",) if kind == "Stat bar"
                  else ("text", "multiline", "number", "key-value")):
        field_kind.addItem(value.title(), value)
    field_kind.setCurrentIndex(field_kind.findData(default_kind))
    content = QPlainTextEdit("0" if default_kind == "number" else kind)
    content.setFixedHeight(76)
    artwork = QComboBox()
    for label, key in image_choices(data).items():
        artwork.addItem(label, key)
    browse = QPushButton("Browse…")
    file_path = [None]
    def choose_file():
        path, _ = QFileDialog.getOpenFileName(dialog, "Choose artwork", "",
                    "Images (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)")
        if path:
            file_path[0] = path
            browse.setText("Replace selected file…")
            artwork.setCurrentIndex(0)
            artwork.setEnabled(False)
    browse.clicked.connect(choose_file)
    image_row = QHBoxLayout()
    image_row.addWidget(artwork, 1)
    image_row.addWidget(browse)
    if not decorative:
        rows.addRow("Information source", mode)
        rows.addRow("Field name", name)
        rows.addRow("Field type", field_kind)
        if image:
            rows.addRow("Artwork", image_row)
        else:
            rows.addRow("Initial content", content)
    from .model import SHAPES
    geometry = QComboBox()
    geometry.addItems(SHAPES)
    if kind in ("Shape", "Frame", "Border"):
        rows.addRow("Shape", geometry)
    appearance = QComboBox()
    for label, value in (("Default", ""), ("Light ink", "#ffffff"), ("Dark ink", "#182628"),
                         ("Gold", "#d7ac75"), ("Silver", "#c4cbd8")):
        appearance.addItem(label, value)
    rows.addRow("Accent", appearance)
    preview = QLabel()
    preview.setWordWrap(True)
    preview.setMinimumHeight(52)
    outer.addWidget(preview)
    def refresh():
        new = mode.currentData() == "new"
        existing = mode.currentData() not in ("static", "new")
        name.setEnabled(new)
        field_kind.setEnabled(new)
        content.setEnabled(not existing)
        artwork.setEnabled(not existing and not file_path[0])
        browse.setEnabled(not existing)
        preview.setText((name.text() + ": " if new else "") +
                        (("Selected artwork" if file_path[0] else artwork.currentText()) if image
                         else content.toPlainText() if not decorative else kind))
        preview.setStyleSheet("padding: 8px; border: 1px solid #687487; color: " +
                              (appearance.currentData() or "#e8edf5"))
    mode.currentIndexChanged.connect(refresh)
    appearance.currentIndexChanged.connect(refresh)
    name.textChanged.connect(refresh)
    content.textChanged.connect(refresh)
    artwork.currentIndexChanged.connect(refresh)
    browse.clicked.connect(refresh)
    refresh()
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                               QDialogButtonBox.StandardButton.Cancel)
    buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Create element")
    outer.addWidget(buttons)
    result = {}
    def accept():
        source = "static" if decorative else mode.currentData()
        value = "" if decorative else artwork.currentData() if image else content.toPlainText()
        if source == "new":
            if not name.text().strip():
                QMessageBox.warning(dialog, "Field name", "Enter a field name.")
                return
            try:
                value = typed_value(field_kind.currentData(), value)
            except ValueError:
                QMessageBox.warning(dialog, "Invalid value", "Enter a valid numeric value.")
                return
        result.update(source=source, name=name.text().strip(), field_kind=field_kind.currentData(),
                      accent=appearance.currentData(), shape=geometry.currentText(),
                      value=value, path=file_path[0] if image and source in ("static", "new") else None)
        dialog.accept()
    buttons.accepted.connect(accept)
    buttons.rejected.connect(dialog.reject)
    return result if dialog.exec() else None
