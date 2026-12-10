"""Property dialogs shared by the editor."""
import json

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                              QDoubleSpinBox, QFormLayout, QLineEdit, QPlainTextEdit,
                              QSpinBox, QVBoxLayout)


def form(parent, title, specifications):
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    layout = QVBoxLayout(dialog)
    fields = QFormLayout()
    layout.addLayout(fields)
    readers = {}
    for key, label, value, options in specifications:
        if isinstance(options, dict):
            widget = QComboBox()
            for name, stored_value in options.items():
                widget.addItem(name, stored_value)
            widget.setCurrentIndex(max(0, widget.findData(value)))
            read = widget.currentData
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
