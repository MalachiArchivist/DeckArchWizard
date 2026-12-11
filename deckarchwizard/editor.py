"""DeckArchWizard desktop workspace."""
from copy import deepcopy
from pathlib import Path
from math import sin
from time import monotonic

from PySide6.QtCore import QPointF, QSignalBlocker, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout,
    QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSlider, QSplitter, QTabBar,
    QToolBar, QToolButton, QVBoxLayout, QWidget, QMenu, QTabWidget, QStyle)

from . import foil, model
from .appearance import APPEARANCES, STYLE, Preferences, user_settings
from .canvas import Canvas
from .dialogs import external_ids, form, image_choices, typed_value, create_element_dialog, preferences_dialog
from .printing import PAPER_SIZES, print_pdf, print_with_dialog
from .render import card_rect, export_png, import_image, transform, rect
from .starters import starters

PROJECT_FILTER = "DeckArchWizard Project (*.deckarch)"


class Editor(QMainWindow):
    def __init__(self, settings=None):
        super().__init__()
        from .branding import app_icon
        self.setWindowIcon(app_icon())
        self.settings = settings
        self.preferences = Preferences.read(settings)
        self.appearance = APPEARANCES[self.preferences.theme]
        self.setStyleSheet(self.appearance.stylesheet)
        self.data = model.project(starters())
        self.saved = deepcopy(self.data)
        self.path = None
        self.undo_states = []
        self.redo_states = []
        self.card_id = self.data["cards"][0]["id"]
        self.selection = None
        self.side = "front"
        self.template_mode = False
        self.preview = False
        self.grid = self.preferences.grid
        self.snap = self.preferences.snap
        self.resize(1440, 900)
        self.canvas = Canvas(self)
        self.foil_timer = QTimer(self, interval=40)
        self.foil_timer.timeout.connect(self.canvas.update)
        self.make_toolbar()
        self.make_workspace()
        self.refresh()

    @property
    def card(self):
        return next((card for card in self.data["cards"] if card["id"] == self.card_id),
                    self.data["cards"][0])

    @property
    def definition(self):
        return next(t for t in self.data["templates"] if t["id"] == self.card["template"])

    @property
    def items(self):
        return self.definition[self.side] if self.template_mode else model.layout(
            self.card, self.definition, self.side)

    @property
    def selected(self):
        return next((item for item in self.items if item["id"] == self.selection), None)

    def make_toolbar(self):
        toolbar = QToolBar("Project")
        toolbar.setObjectName("projectToolbar")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        icons = {'New': QStyle.StandardPixmap.SP_FileIcon, 'Open': QStyle.StandardPixmap.SP_DialogOpenButton, 'Save': QStyle.StandardPixmap.SP_DialogSaveButton, 'Save As': QStyle.StandardPixmap.SP_DialogSaveButton, 'Undo': QStyle.StandardPixmap.SP_ArrowBack, 'Redo': QStyle.StandardPixmap.SP_ArrowForward}
        for name, key, callback in (
            ("New", "Ctrl+N", self.new), ("Open", "Ctrl+O", self.open),
            ("Save", "Ctrl+S", self.save), ("Save As", "Ctrl+Shift+S", self.save_as),
            ("Undo", "Ctrl+Z", self.undo), ("Redo", "Ctrl+Y", self.redo),
            ("Fit", "Ctrl+0", self.fit), ("Export PNG", "Ctrl+E", self.export),
            ("Print…", "Ctrl+P", self.print_native), ("Save PDF…", "Ctrl+Shift+P", self.print_cards),
        ):
            action = QAction(name, self)
            if name in icons:
                action.setIcon(self.style().standardIcon(icons[name]))
            action.setShortcut(QKeySequence(key))
            action.triggered.connect(callback)
            if name == "Export PNG":
                self.export_action = action
                self.addAction(action)
            else:
                toolbar.addAction(action)
            if name == "Undo":
                self.undo_action = action
            if name == "Redo":
                self.redo_action = action
        self.zoom_picker = QComboBox()
        for label, scale in (("Fit to view", 1), ("Fit × ⅓", 0.33), ("Fit × ½", 0.5),
                             ("Fit × 1.5", 1.5), ("Fit × 2", 2), ("Fit × 3", 3)):
            self.zoom_picker.addItem(label, scale)
        self.zoom_picker.currentIndexChanged.connect(self.zoom_changed)
        toolbar.addWidget(self.zoom_picker)
        toolbar.addSeparator()
        self.settings_action = QAction("Settings…", self)
        self.settings_action.setShortcut(QKeySequence("Ctrl+,"))
        self.settings_action.triggered.connect(self.edit_preferences)
        toolbar.addAction(self.settings_action)
        for key, callback in (("Delete", self.remove), ("Ctrl+D", self.duplicate)):
            action = QAction(self)
            action.setShortcut(QKeySequence(key))
            action.triggered.connect(callback)
            self.addAction(action)

    def make_workspace(self):
        splitter = QSplitter()
        self.setCentralWidget(splitter)
        left = QWidget()
        sidebar = QScrollArea()
        sidebar.setObjectName("collectionPanel")
        left.setObjectName("collectionContent")
        sidebar.setWidgetResizable(True)
        sidebar.setFrameShape(QScrollArea.Shape.NoFrame)
        sidebar.setMinimumWidth(218)
        sidebar.setMaximumWidth(300)
        sidebar.setWidget(left)
        left_box = QVBoxLayout(left)
        left_box.setContentsMargins(14, 18, 14, 14)
        left_box.setSpacing(5)
        brand = QLabel("DeckArchWizard")
        brand.setObjectName("studioBrand")
        left_box.addWidget(brand)
        edition = QLabel("CARD DESIGN STUDIO")
        edition.setObjectName("studioEdition")
        left_box.addWidget(edition)
        pages = QTabWidget()
        pages.setObjectName("studioTools")
        left_box.addWidget(pages, 1)
        collection = QWidget()
        collection.setObjectName("studioToolPage")
        collection_box = QVBoxLayout(collection)
        collection_box.setContentsMargins(8, 12, 8, 8)
        pages.addTab(collection, "Cards")
        self.heading(collection_box, "Collection")
        self.card_picker = QComboBox()
        self.card_picker.currentIndexChanged.connect(self.change_card)
        collection_box.addWidget(self.card_picker)
        self.button(collection_box, "Add Card", self.add_card)
        self.button(collection_box, "Card Details", self.card_details)
        self.button(collection_box, "Collection && Format", self.collection_details)
        self.heading(collection_box, "Template")
        self.template_picker = QComboBox()
        self.template_picker.activated.connect(self.apply_template)
        collection_box.addWidget(self.template_picker)
        self.button(collection_box, "Save Layout as Template", self.save_template)
        self.edit_template = QCheckBox("Edit shared template")
        self.edit_template.toggled.connect(self.set_template_mode)
        collection_box.addWidget(self.edit_template)
        self.heading(collection_box, "Card Style")
        self.style_picker = QComboBox()
        self.style_picker.activated.connect(self.apply_style)
        collection_box.addWidget(self.style_picker)
        collection_box.addStretch()
        elements = QWidget()
        elements.setObjectName("studioToolPage")
        elements_box = QVBoxLayout(elements)
        elements_box.setContentsMargins(8, 12, 8, 8)
        pages.addTab(elements, "Elements")
        self.heading(elements_box, "Elements & Fields")
        self.kind_picker = QComboBox()
        self.kind_picker.addItems(model.KINDS)
        self.kind_picker.hide()
        self.element_menu = QMenu(self)
        for category, kinds in (
            ("Content", ("Text", "Description", "Image")),
            ("Information & stats", ("Key-value", "Statistic", "Table", "Stat bar", "Repeating")),
            ("Decoration", ("Shape", "Border", "Frame", "Divider", "Background")),
            ("Identification", ("Card code", "Icon")),
        ):
            submenu = self.element_menu.addMenu(category)
            for kind in kinds:
                action = submenu.addAction(kind)
                action.triggered.connect(lambda checked=False, k=kind: self.add_element_kind(k))
        palette_button = QPushButton("Add element…")
        palette_button.setObjectName("studioPrimary")
        palette_button.setMenu(self.element_menu)
        elements_box.addWidget(palette_button)
        for group in (("Text", "Image"), ("Statistic", "Shape")):
            row = QHBoxLayout()
            for kind in group:
                self.button(row, "+ " + kind,
                            lambda checked=False, k=kind: self.add_element_kind(k))
            elements_box.addLayout(row)
        self.button(elements_box, "Edit Fields", self.edit_fields)
        self.button(elements_box, "Edit Card Values", self.edit_values)
        self.button(elements_box, "Import Image", self.add_image)
        elements_box.addStretch()
        splitter.addWidget(sidebar)

        center = QWidget()
        center.setObjectName("studioWorkspace")
        center_box = QVBoxLayout(center)
        center_box.setContentsMargins(18, 12, 18, 14)
        center_box.setSpacing(8)
        header = QWidget()
        header.setObjectName("studioHeader")
        header_box = QVBoxLayout(header)
        header_box.setContentsMargins(10, 7, 10, 7)
        header_box.setSpacing(7)
        identity = QHBoxLayout()
        self.workspace_card = QLabel()
        self.workspace_card.setObjectName("studioCardTitle")
        self.workspace_card.setTextFormat(Qt.TextFormat.PlainText)
        self.workspace_card.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        identity.addWidget(self.workspace_card, 1)
        self.workspace_mode = QLabel()
        self.workspace_mode.setObjectName("studioMode")
        identity.addWidget(self.workspace_mode)
        header_box.addLayout(identity)
        face_row = QHBoxLayout()
        self.side_picker = QTabBar()
        self.side_picker.setObjectName("cardFaces")
        self.side_picker.setAccessibleName("Card face")
        self.side_picker.setExpanding(False)
        self.side_picker.setDrawBase(False)
        for face in ("Front", "Back"):
            self.side_picker.addTab(face)
        self.side_picker.currentChanged.connect(
            lambda index: self.change_surface(self.side_picker.tabText(index)) if index >= 0 else None)
        face_row.addWidget(self.side_picker)
        self.background_button = self.button(face_row, "Background Colors…", self.edit_background)
        face_row.addStretch()
        self.export_button = QToolButton()
        self.export_button.setObjectName("studioExport")
        self.export_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.export_button.setDefaultAction(self.export_action)
        face_row.addWidget(self.export_button)
        header_box.addLayout(face_row)
        center_box.addWidget(header)
        viewbar = QWidget()
        viewbar.setObjectName('studioViewbar')
        viewbox = QVBoxLayout(viewbar)
        viewbox.setContentsMargins(10, 5, 10, 5)
        viewbox.setSpacing(4)
        controls = QHBoxLayout()
        self.workspace_checks = {}
        for label, key in (("Grid && safe zone", "grid"), ("Snap to grid", "snap"),
                           ("Preview", "preview")):
            check = QCheckBox(label)
            check.setChecked(getattr(self, key))
            check.toggled.connect(lambda enabled, key=key: self.canvas_option(key, enabled))
            self.workspace_checks[key] = check
            controls.addWidget(check)
        controls.addStretch()
        viewbox.addLayout(controls)
        foil_row = QHBoxLayout()
        foil_row.addWidget(QLabel("Foil tilt"))
        self.foil_tilt = QSlider(Qt.Orientation.Horizontal)
        self.foil_tilt.setRange(-100, 100)
        self.foil_tilt.setValue(0)
        self.foil_tilt.setFixedWidth(160)
        self.foil_tilt.setAccessibleName("Foil tilt")
        self.foil_tilt.valueChanged.connect(lambda _: self.canvas.update())
        foil_row.addWidget(self.foil_tilt)
        self.animate_foil = QCheckBox("Animate")
        self.animate_foil.toggled.connect(self.toggle_foil_animation)
        foil_row.addWidget(self.animate_foil)
        foil_row.addStretch()
        viewbox.addLayout(foil_row)
        center_box.addWidget(viewbar)
        center_box.addWidget(self.canvas, 1)
        splitter.addWidget(center)
        splitter.setCollapsible(1, False)
        splitter.setStretchFactor(1, 1)

        right = QWidget()
        right.setObjectName("inspectorPanel")
        right.setMinimumWidth(260)
        right.setMaximumWidth(360)
        right_box = QVBoxLayout(right)
        right_box.setContentsMargins(14, 18, 14, 14)
        right_box.setSpacing(5)
        inspector_title = QLabel("Inspector")
        inspector_title.setObjectName("studioInspectorTitle")
        right_box.addWidget(inspector_title)
        self.heading(right_box, "Selected element")
        self.details = QLabel()
        self.details.setObjectName("selectionSummary")
        self.details.setWordWrap(True)
        right_box.addWidget(self.details)
        self.edit_button = self.button(right_box, "Edit Selected Element", self.edit_element)
        self.edit_button.setObjectName("studioPrimary")
        self.foil_button = self.button(right_box, "Foil Settings", self.edit_foil)
        self.heading(right_box, "Align to card")
        self.alignment_buttons = []
        for group in (((1, "Left"), (2, "H center"), (3, "Right")),
                      ((4, "Top"), (5, "V center"), (6, "Bottom"))):
            row = QHBoxLayout()
            for index, label in group:
                button = self.button(row, label, lambda checked=False, i=index: self.align(i))
                self.alignment_buttons.append(button)
            right_box.addLayout(row)
        self.heading(right_box, "Layers")
        self.layers = QListWidget()
        self.layers.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.layers.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.layers.currentItemChanged.connect(self.layer_selected)
        self.layers.itemDoubleClicked.connect(lambda _: self.edit_element())
        right_box.addWidget(self.layers, 1)
        for controls in (
            (("Raise", lambda: self.move_layer(1)), ("Lower", lambda: self.move_layer(-1))),
            (("Show / Hide", lambda: self.toggle_layer("visible")),
             ("Lock / Unlock", lambda: self.toggle_layer("locked"))),
            (("Duplicate", self.duplicate), ("Delete", self.remove)),
        ):
            row = QHBoxLayout()
            for label, callback in controls:
                self.button(row, label, callback)
            right_box.addLayout(row)
        self.button(right_box, "Check Card", self.check_card)
        splitter.addWidget(right)
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(2, False)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([250, 900, 290])

    @staticmethod
    def heading(layout, label):
        heading = QLabel(label)
        heading.setProperty("section", True)
        layout.addWidget(heading)

    @staticmethod
    def button(layout, label, callback):
        button = QPushButton(label)
        button.clicked.connect(callback)
        layout.addWidget(button)
        return button

    def refresh(self):
        self.card_id = self.card["id"]
        with QSignalBlocker(self.card_picker):
            self.card_picker.clear()
            for card in self.data["cards"]:
                self.card_picker.addItem(model.card_code(self.data, card), card["id"])
            self.card_picker.setCurrentIndex(self.card_picker.findData(self.card_id))
        with QSignalBlocker(self.template_picker):
            self.template_picker.clear()
            for definition in self.data["templates"]:
                self.template_picker.addItem(definition["name"], definition["id"])
            self.template_picker.setCurrentIndex(self.template_picker.findData(self.definition["id"]))
        with QSignalBlocker(self.style_picker):
            self.style_picker.clear()
            if not self.template_mode:
                self.style_picker.addItem("Inherit template style", "")
            for name in model.PRESETS:
                self.style_picker.addItem(name, name)
            preset = self.definition["preset"] if self.template_mode else self.card["preset"]
            self.style_picker.setCurrentIndex(self.style_picker.findData(preset))
        with QSignalBlocker(self.layers):
            self.layers.clear()
            for item in reversed(self.items):
                indicators = (" [hidden]" if not item["visible"] else "") + (" [locked]" if item["locked"] else "")
                field = next((field["name"] for field in self.definition["fields"]
                              if field["id"] == item["binding"]), "")
                label = item["kind"] + (f" · {field}" if field else "") + indicators
                if foil.settings(item)["profile"] != "None":
                    label += " [foil]"
                row = QListWidgetItem(label)
                row.setToolTip(label)
                row.setData(Qt.ItemDataRole.UserRole, item["id"])
                self.layers.addItem(row)
                if item["id"] == self.selection:
                    self.layers.setCurrentItem(row)
        self.update_selection()
        available = any(item["visible"] and item["opacity"] and
                        foil.settings(item)["profile"] != "None" for item in self.items)
        self.foil_tilt.setEnabled(available)
        self.animate_foil.setEnabled(available)
        if not available:
            self.animate_foil.setChecked(False)
        self.undo_action.setEnabled(bool(self.undo_states))
        self.redo_action.setEnabled(bool(self.redo_states))
        with QSignalBlocker(self.side_picker):
            self.side_picker.setCurrentIndex(0 if self.side == "front" else 1)
        code = model.card_code(self.data, self.card)
        context = f'{code}  /  {self.definition["name"]}'
        self.workspace_card.setText(context)
        self.workspace_card.setToolTip(context)
        self.workspace_mode.setText("SHARED TEMPLATE" if self.template_mode else "CARD")
        self.background_button.setToolTip(
            f"Set a solid color or gradient on the {self.side}.")
        dirty = self.data != self.saved
        name = self.path.name if self.path else "Untitled project"
        self.setWindowTitle(f'{"* " if dirty else ""}{name} — DeckArchWizard')
        self.update_status()

    def update_status(self):
        fmt = self.data["format"]
        state = "Unsaved changes" if self.data != self.saved else ("Saved" if self.path else "New")
        scale, _ = self.canvas.coordinates()
        zoom = scale * 25.4 / fmt["dpi"] * 100
        self.statusBar().showMessage(f'{self.data["collection"]["name"]}    |    '
            f'{fmt["width"]:g} × {fmt["height"]:g} in    |    {fmt["dpi"]} DPI    |    '
            f'{zoom:.0f}% of export pixels    |    {state}')

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_status()

    def select(self, identifier):
        self.selection = identifier
        with QSignalBlocker(self.layers):
            self.layers.setCurrentRow(-1)
            for i in range(self.layers.count()):
                if self.layers.item(i).data(Qt.ItemDataRole.UserRole) == identifier:
                    self.layers.setCurrentRow(i)
                    break
        self.update_selection()

    def layer_selected(self, current, previous):
        self.selection = current.data(Qt.ItemDataRole.UserRole) if current else None
        self.update_selection()

    def update_selection(self):
        item = self.selected
        self.edit_button.setEnabled(item is not None and not item["locked"])
        self.foil_button.setEnabled(item is not None and not item["locked"])
        for button in self.alignment_buttons:
            button.setEnabled(item is not None and not item["locked"])
        self.details.setText(
            f'{item["kind"]}\nX {item["x"]:.2f}   Y {item["y"]:.2f} mm\n'
            f'{item["w"]:.2f} × {item["h"]:.2f} mm   ·   {item["rotation"]:g}°'
            if item else "Select an element on the canvas or in Layers.")
        self.canvas.update()

    def edit_preferences(self):
        updated = preferences_dialog(self, self.preferences)
        if updated is None or updated == self.preferences:
            return
        if self.settings is not None and not updated.write(self.settings):
            self.error("Could not save DeckArchWizard settings.")
            return
        previous = self.preferences
        self.preferences = updated
        if updated.theme != previous.theme:
            self.appearance = APPEARANCES[updated.theme]
            self.setStyleSheet(self.appearance.stylesheet)
        for key in ("grid", "snap"):
            if getattr(previous, key) != getattr(updated, key):
                self.workspace_checks[key].setChecked(getattr(updated, key))
        self.canvas.update()

    def canvas_option(self, key, enabled):
        setattr(self, key, enabled)
        self.canvas.update()

    def toggle_foil_animation(self, enabled):
        if enabled:
            self.foil_timer.start()
        else:
            self.foil_timer.stop()
        self.canvas.update()

    @property
    def preview_tilt(self):
        return 100 * sin(monotonic() * 1.8) if self.foil_timer.isActive() else self.foil_tilt.value()

    def zoom_changed(self, index):
        self.canvas.zoom = self.zoom_picker.itemData(index)
        self.canvas.update()
        self.update_status()

    def fit(self):
        self.canvas.pan = QPointF()
        self.zoom_picker.setCurrentIndex(0)
        self.canvas.update()

    def record(self, before):
        if self.data != before:
            self.undo_states.append(before)
            self.redo_states.clear()
        self.refresh()

    def change(self, callback):
        before = deepcopy(self.data)
        try:
            callback()
            model.validate(self.data)
        except (ValueError, OSError, OverflowError) as exc:
            self.data = before
            self.refresh()
            self.error(exc)
            return False
        self.record(before)
        return True

    def restore(self, states, destination):
        if states:
            destination.append(self.data)
            self.data = states.pop()
            self.refresh()

    def undo(self):
        self.restore(self.undo_states, self.redo_states)

    def redo(self):
        self.restore(self.redo_states, self.undo_states)

    def replace(self, changed):
        self.set_items([changed if item["id"] == changed["id"] else item for item in self.items])

    def set_items(self, items):
        if self.template_mode:
            self.definition[self.side] = items
        else:
            model.set_layout(self.card, self.definition, self.side, items)

    def change_card(self, index):
        if index >= 0:
            self.card_id = self.card_picker.itemData(index)
            self.selection = None
            self.refresh()

    def change_surface(self, side):
        self.side = side.lower()
        self.selection = None
        self.refresh()

    def set_template_mode(self, enabled):
        self.template_mode = enabled
        self.selection = None
        self.refresh()

    def apply_template(self, index):
        target = self.template_picker.itemData(index)
        if target == self.card["template"]:
            return
        if self.card["layouts"] and QMessageBox.question(self, "Apply Template",
               "Replace this card’s layout overrides with the selected template?") != QMessageBox.StandardButton.Yes:
            self.refresh()
            return
        self.selection = None

        def apply():
            self.card["template"] = target
            self.card["layouts"] = {}

        self.change(apply)

    def apply_style(self, index):
        target = self.definition if self.template_mode else self.card
        preset = self.style_picker.itemData(index)
        self.change(lambda: target.update(preset=preset))

    def background_layer(self):
        return next((item for item in reversed(self.items)
                     if item["kind"] == "Background" and item["visible"]), None)

    def edit_background(self):
        """Edit a surface background without unlocking its decorative layer."""
        from PySide6.QtGui import QColor
        existing = self.background_layer()
        edit = form(self, "Card Background — " + self.side.title(), [
            ("fill", "Base color (blank = style default)", existing["fill"] if existing else "", None),
            ("gradient", "Gradient end (blank = solid)", existing["gradient"] if existing else "", None),
        ])
        if edit is None:
            return
        if any(edit[key] and not QColor(edit[key]).isValid() for key in ("fill", "gradient")):
            self.error("Choose valid background colors or leave them blank.")
            return
        self.set_background(edit["fill"], edit["gradient"])

    def set_background(self, fill, gradient=""):
        from PySide6.QtGui import QColor
        if any(value and not QColor(value).isValid() for value in (fill, gradient)):
            raise ValueError("Invalid background color.")
        existing = self.background_layer()
        if existing is not None:
            return self.change(lambda: self.replace(dict(existing, fill=fill, gradient=gradient)))
        bounds = card_rect(self.data)
        item = model.element("Background", 0, 0, bounds.width(), bounds.height(),
                             fill=fill, gradient=gradient, locked=True, thickness=0, radius=0)
        return self.change(lambda: self.set_items([item, *self.items]))

    def add_card(self):
        def create():
            self.card_id = model.add_card(self.data, self.definition["id"])["id"]
            self.selection = None
        self.change(create)

    def save_template(self):
        name, accepted = QInputDialog.getText(self, "Save Layout as Template", "Template name")
        if not accepted or not name.strip():
            return
        definition = deepcopy(self.definition)
        definition.update(id=model.uid(), name=name.strip(),
                          preset=(self.definition["preset"] if self.template_mode else
                                  self.card["preset"] or self.definition["preset"]))
        for side in model.SURFACES:
            if not self.template_mode:
                definition[side] = deepcopy(model.layout(self.card, self.definition, side))
        self.change(lambda: self.data["templates"].append(definition))

    def add_element_kind(self, kind):
        self.kind_picker.setCurrentText(kind)
        settings = create_element_dialog(self, kind, self.definition["fields"], self.data)
        if settings is not None:
            self.add_element(settings)

    def add_element(self, settings=None):
        kind = self.kind_picker.currentText()
        bounds = card_rect(self.data)
        width, height = bounds.width(), bounds.height()
        if kind == "Background":
            item = model.element(kind, 0, 0, width, height, thickness=0, radius=0)
        elif kind in ("Border", "Frame"):
            item = model.element(kind, width * 0.04, height * 0.04, width * 0.92, height * 0.92)
        else:
            sizes = {"Image": (0.65, 0.35), "Icon": (0.18, 0.13),
                     "Table": (0.8, 0.22), "Repeating": (0.8, 0.22),
                     "Description": (0.8, 0.18), "Divider": (0.8, 0.025),
                     "Stat bar": (0.6, 0.055), "Statistic": (0.45, 0.07),
                     "Shape": (0.45, 0.2), "Card code": (0.45, 0.065)}
            wf, hf = sizes.get(kind, (0.75, 0.1))
            w, h = width * wf, height * hf
            content = {"Text": "Text", "Description": "Description",
                       "Key-value": "Label: Value", "Statistic": "Stat: 0",
                       "Table": "Label | Value", "Repeating": "Item 1",
                       "Stat bar": "50"}.get(kind, "")
            item = model.element(kind, (width-w)/2, (height-h)/2, w, h, text=content)
        if settings is None:
            self.insert(item, bottom=kind == "Background")
            return
        self.insert_configured_element(item, settings)

    def insert_configured_element(self, item, settings):
        """Insert the field, asset and layer as one undoable operation."""
        source = settings["source"]
        try:
            asset = import_image(settings["path"]) if settings.get("path") else None
        except (OSError, ValueError) as exc:
            self.error(exc)
            return False
        def apply():
            value = settings["value"]
            if item["kind"] in ("Shape", "Frame", "Border"):
                item["shape"] = settings.get("shape", "Rounded rectangle")
            accent = settings.get("accent", "")
            if accent:
                item["stroke" if item["kind"] in ("Shape", "Border", "Frame", "Background", "Divider", "Stat bar") else "color"] = accent
            if asset is not None:
                value = model.uid()
                self.data["assets"][value] = asset
            if source == "new":
                kind = settings["field_kind"]
                value = typed_value(kind, value)
                if not model.value_valid(kind, value, self.data["assets"]):
                    raise ValueError("Invalid initial field value.")
                definition = model.field(settings["name"], kind=kind)
                self.definition["fields"].append(definition)
                item["binding"] = definition["id"]
                item["text"] = ""
                if self.template_mode:
                    definition["default"] = value
                else:
                    self.card["values"][definition["id"]] = value
            elif source == "static":
                item["text"] = str(value)
            else:
                if self.element_field(item, source) is None:
                    raise ValueError("Choose a compatible existing information field.")
                item["binding"] = source
                item["text"] = ""
            self.selection = item["id"]
            items = [item, *self.items] if item["kind"] == "Background" else [*self.items, item]
            self.set_items(items)
        return self.change(apply)

    def insert(self, item, bottom=False):
        self.selection = item["id"]
        items = [item, *self.items] if bottom else [*self.items, item]
        self.change(lambda: self.set_items(items))

    def duplicate(self):
        item = self.selected
        if item:
            self.insert(dict(item, id=model.uid(), x=item["x"] + 2, y=item["y"] + 2, locked=False))

    def remove(self):
        item = self.selected
        if item and not item["locked"]:
            items = [layer for layer in self.items if layer["id"] != item["id"]]
            self.selection = None
            self.change(lambda: self.set_items(items))

    def toggle_layer(self, key):
        item = self.selected
        if item:
            self.change(lambda: self.replace(dict(item, **{key: not item[key]})))

    def move_layer(self, delta):
        item = self.selected
        if item and not item["locked"]:
            items = list(self.items)
            index = items.index(item)
            target = index + delta
            if 0 <= target < len(items):
                items[index], items[target] = items[target], items[index]
                self.change(lambda: self.set_items(items))

    def align(self, index):
        item = self.selected
        if index not in range(1, 7) or not item or item["locked"]:
            return
        bounds = card_rect(self.data)
        box = transform(item).mapRect(rect(item))
        dx = (0, -box.left(), bounds.center().x() - box.center().x(),
              bounds.right() - box.right(), 0, 0, 0)
        dy = (0, 0, 0, 0, -box.top(), bounds.center().y() - box.center().y(),
              bounds.bottom() - box.bottom())
        self.change(lambda: self.replace(dict(item, x=item["x"] + dx[index], y=item["y"] + dy[index])))

    def edit_element(self):
        item = self.selected
        if not item or item["locked"]:
            return
        is_image = item["kind"] in ("Image", "Icon")
        binding = {"No binding": ""}
        for field in self.definition["fields"]:
            if is_image == (field["kind"] == "image"):
                binding[f'{field["name"]} [{field["id"][:8]}]'] = field["id"]
        if item["binding"] and item["binding"] not in binding.values():
            binding["Current invalid binding"] = item["binding"]
        specs = [
            (key, label, item[key], limits) for key, label, limits in (
                ("x", "X (mm)", (-10000, 10000, 2)), ("y", "Y (mm)", (-10000, 10000, 2)),
                ("w", "Width (mm)", (0.01, 10000, 2)), ("h", "Height (mm)", (0.01, 10000, 2)),
                ("rotation", "Rotation (°)", (-360, 360, 2)),
                ("opacity", "Opacity (%)", (0, 100, 1)),
                ("thickness", "Stroke width (mm)", (0, 100, 2)),
                ("radius", "Corner radius (mm)", (0, 100, 2)),
                ("size", "Text size (mm)", (0.1, 100, 2)),
                ("fill", "Fill color", None), ("stroke", "Stroke color", None),
                ("color", "Text color", None), ("gradient", "Gradient end color", None),
                ("font", "Font family", None), ("italic", "Italic", None),
            )]
        if item["kind"] in ("Shape", "Frame", "Border"):
            specs.append(("shape", "Shape", item.get("shape", "Rounded rectangle"),
                          {name: name for name in model.SHAPES}))
        current_value = self.element_content(item)
        specs += [("binding", "Information field", item["binding"], binding),
                  ("text", "Image" if is_image else "Content", current_value,
                   image_choices(self.data) if is_image else "multiline")]
        changes = form(self, f'{item["kind"]} Properties', specs)
        if changes is not None:
            from PySide6.QtGui import QColor
            if any(changes[k] and not QColor(changes[k]).isValid()
                   for k in ("fill", "stroke", "color", "gradient")):
                self.error("Enter a valid color name or hex color.")
                return
            # A geometry-only edit must not freeze an inherited value or overwrite
            # a different field when the binding changes.
            if str(changes["text"]) == str(current_value):
                changes.pop("text")
            self.change(lambda: self.apply_element_properties(item, changes))

    def element_field(self, item, binding):
        is_image = item["kind"] in ("Image", "Icon")
        return next((f for f in self.definition["fields"]
                     if f["id"] == binding and (f["kind"] == "image") == is_image), None)

    def element_content(self, item):
        target = self.element_field(item, item["binding"])
        if target is None:
            return item["text"]
        return target["default"] if self.template_mode else model.field_value(self.card, target)

    def apply_element_properties(self, item, changes):
        changes = dict(changes)
        target = self.element_field(item, changes.get("binding", item["binding"]))
        if target is not None and "text" in changes:
            value = typed_value(target["kind"], changes.pop("text"))
            if not model.value_valid(target["kind"], value, self.data["assets"]):
                raise ValueError("Enter a valid field value.")
            if self.template_mode:
                target["default"] = value
            else:
                self.card["values"][target["id"]] = value
        self.replace(dict(item, **changes))

    def edit_foil(self):
        item = self.selected
        if not item or item["locked"]:
            return
        settings = foil.settings(item)
        template_item = None if self.template_mode else next(
            (layer for layer in self.definition[self.side] if layer["id"] == item["id"]), None)
        specifications = [
            ("profile", "Finish", settings["profile"], {name: name for name in foil.PROFILES}),
            ("intensity", "Intensity (%)", round(settings["intensity"]), (0, 100, 0)),
            ("reflectivity", "Reflectivity (%)", round(settings["reflectivity"]), (0, 100, 0)),
            ("direction", "Direction (°)", round(settings["direction"]), (0, 360, 0)),
            ("spectrum", "Spectrum", settings["spectrum"], {name: name for name in foil.SPECTRA}),
            ("pattern", "Pattern", settings["pattern"], {name: name for name in foil.PATTERNS}),
        ]
        if template_item is not None:
            specifications.append(("inherit", "Use shared template foil", False, None))
        result = form(self, "Foil Settings", specifications)
        if result is None:
            return
        updated = dict(item)
        if result.pop("inherit", False):
            updated.pop("foil", None)
            if "foil" in template_item:
                updated["foil"] = template_item["foil"]
        else:
            updated["foil"] = dict(item.get("foil", {}), **result)
        self.change(lambda: self.replace(updated))

    def add_image(self):
        name, _ = QFileDialog.getOpenFileName(self, "Import Image", "",
                                               "Images (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)")
        if not name:
            return
        try:
            asset = import_image(name)
        except (OSError, ValueError) as exc:
            self.error(exc)
            return
        key = model.uid()

        def add():
            self.data["assets"][key] = asset
            selected = self.selected
            if selected and selected["kind"] in ("Image", "Icon") and not selected["locked"]:
                self.apply_element_properties(selected, {"text": key})
            else:
                item = model.element("Image", text=key)
                self.selection = item["id"]
                self.set_items([*self.items, item])

        self.change(add)

    def edit_fields(self):
        definition = self.definition
        fields = definition["fields"]
        choices = ["Add a field", *[f'{field["name"]} [{field["id"][:8]}]' for field in fields]]
        choice, accepted = QInputDialog.getItem(self, "Template Fields", "Field", choices, editable=False)
        if not accepted:
            return
        index = choices.index(choice) - 1
        original = fields[index] if index >= 0 else model.field("")
        types = {kind: kind for kind in model.FIELD_TYPES}
        # Keep a field type stable once defined so its card values remain valid.
        if index >= 0:
            types = {original["kind"]: original["kind"]}
        specs = [("name", "Name", original["name"], None),
                 ("kind", "Type", original["kind"], types),
                 ("required", "Required by template", original["required"], None),
                 ("collection", "Required by collection", original["id"] in
                  self.data["collection"]["required"], None)]
        if index >= 0:
            specs += [("default", "Default", original["default"],
                       image_choices(self.data) if original["kind"] == "image" else "multiline"),
                      ("remove", "Remove field from this template", False, None)]
        edit = form(self, "Edit Shared Field", specs)
        if edit is None:
            return

        def apply():
            required = self.data["collection"]["required"]
            key = original["id"]
            if edit.get("remove"):
                fields.pop(index)
                # Leave field values and bindings intact so Check Card can identify broken bindings.
                return
            if not edit["name"].strip():
                raise ValueError("Enter a field name.")
            updated = dict(original, name=edit["name"].strip(), kind=edit["kind"],
                           required=edit["required"],
                           default=typed_value(edit["kind"], edit.get("default", "")))
            if edit["collection"] and key not in required:
                required.append(key)
            if not edit["collection"] and key in required:
                required.remove(key)
            if index < 0:
                fields.append(updated)
            else:
                fields[index] = updated

        self.change(apply)

    def edit_values(self):
        fields = self.definition["fields"]
        if not fields:
            self.error("Create a field with Edit Fields first.")
            return
        specs = []
        for field in fields:
            key, kind = field["id"], field["kind"]
            options = image_choices(self.data) if kind == "image" else (
                "multiline" if kind in ("multiline", "key-value") else None)
            specs.append((key, field["name"], model.field_value(self.card, field), options))
            specs.append(("inherit_" + key, "Use template default", key not in self.card["values"], None))
        edit = form(self, "Edit Card Information", specs)
        if edit is None:
            return
        def apply():
            for field in fields:
                key, kind = field["id"], field["kind"]
                value = typed_value(kind, edit[key])
                if edit["inherit_" + key] and value == model.field_value(self.card, field):
                    self.card["values"].pop(key, None)
                else:
                    if not model.value_valid(kind, value, self.data["assets"]):
                        raise ValueError("Invalid value: " + field["name"])
                    self.card["values"][key] = value
        self.change(apply)

    def check_card(self):
        issues = model.issues(self.data, self.card, self.definition)
        QMessageBox.information(self, "Card Validation", "\n".join(issues) or "The card passes validation.")

    def collection_details(self):
        collection, fmt = self.data["collection"], self.data["format"]
        edit = form(self, "Collection & Format", [
            ("name", "Collection name", collection["name"], None),
            ("prefix", "Code prefix", collection["prefix"], None),
            ("series", "Set identifier", collection["series"], None),
            ("pattern", "Code pattern", collection["pattern"], None),
            ("width", "Width (in)", float(fmt["width"]), (0.01, 100, 3)),
            ("height", "Height (in)", float(fmt["height"]), (0.01, 100, 3)),
            ("dpi", "Resolution (DPI)", fmt["dpi"], (1, 2400, 0)),
            ("bleed", "Bleed per edge (in)", float(fmt["bleed"]), (0, 5, 3)),
            ("safe", "Safe inset (in)", float(fmt["safe"]), (0, 50, 3)),
        ])
        if edit:
            def apply():
                fmt.update({key: edit[key] for key in fmt.keys() & edit.keys()})
                collection.update({key: edit[key] for key in collection.keys() & edit.keys()})
            self.change(apply)

    def card_details(self):
        import json
        card = self.card
        edit = form(self, "Card Details", [
            ("code", "Collector code override", card["code"], None),
            ("revision", "Revision", card["revision"], (1, 999999, 0)),
            ("variant", "Variant", card["variant"], None),
            ("external", "External identifiers (JSON)", json.dumps(card["external"], ensure_ascii=False),
             "multiline"),
        ])
        if edit:
            def apply():
                card.update(dict(edit, external=external_ids(edit["external"])))
            self.change(apply)

    def error(self, message):
        QMessageBox.warning(self, "DeckArchWizard", str(message))

    def confirm_discard(self):
        if self.data == self.saved:
            return True
        buttons = (QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard |
                   QMessageBox.StandardButton.Cancel)
        result = QMessageBox.question(self, "Unsaved Changes", "Save project changes?", buttons)
        if result == QMessageBox.StandardButton.Save:
            return self.save()
        return result == QMessageBox.StandardButton.Discard

    def reset(self, data, path=None):
        self.data = data
        self.path = path
        self.saved = deepcopy(data)
        self.undo_states.clear()
        self.redo_states.clear()
        self.card_id = data["cards"][0]["id"]
        self.selection = None
        self.edit_template.setChecked(False)
        self.animate_foil.setChecked(False)
        self.foil_tilt.setValue(0)
        self.side = "front"
        self.fit()
        self.refresh()

    def new(self):
        if self.confirm_discard():
            self.reset(model.project(starters()))

    def open(self):
        if not self.confirm_discard():
            return
        name, _ = QFileDialog.getOpenFileName(self, "Open Project", "", PROJECT_FILTER)
        if name:
            try:
                self.reset(model.load(name), Path(name))
            except (ValueError, OSError) as exc:
                self.error(exc)

    @staticmethod
    def suffix(name, extension):
        path = Path(name)
        return path if path.suffix.lower() == extension else Path(str(path) + extension)

    def write_project(self, path):
        try:
            model.save(path, self.data)
        except (ValueError, OSError) as exc:
            self.error(exc)
            return False
        self.path = path
        self.saved = deepcopy(self.data)
        self.refresh()
        return True

    def save(self):
        return self.write_project(self.path) if self.path else self.save_as()

    def save_as(self):
        name, _ = QFileDialog.getSaveFileName(self, "Save Project", str(self.path or ""), PROJECT_FILTER)
        return bool(name) and self.write_project(self.suffix(name, ".deckarch"))

    def export(self):
        settings = form(self, "Export PNG", [
            ("side", "Surface", self.side, {"Front": "front", "Back": "back"}),
            ("finish", "Output", "digital", {"Digital card": "digital", "Base artwork": "base",
                                             "Foil mask": "mask"}),
            ("bleed", "Include bleed", False, None),
        ])
        if settings is None:
            return
        warnings = model.issues(self.data, self.card, self.definition) if settings["finish"] != "mask" else []
        if warnings and QMessageBox.question(self, "Card Validation",
                "\n".join(warnings) + "\n\nExport anyway?") != QMessageBox.StandardButton.Yes:
            return
        name, _ = QFileDialog.getSaveFileName(self, "Export PNG", "", "PNG Image (*.png)")
        if name:
            try:
                export_png(self.suffix(name, ".png"), self.data, self.card, self.definition,
                           settings["side"], settings["bleed"],
                           finish=settings["finish"], tilt=self.foil_tilt.value())
                self.statusBar().showMessage("PNG exported", 4000)
            except (ValueError, OSError) as exc:
                self.error(exc)

    def print_options(self):
        return form(self, "Card Sheet Settings", [
            ("scope", "Cards", "collection", {"Whole collection": "collection", "Selected card": "card"}),
            ("paper", "Paper", "US Letter", {name: name for name in PAPER_SIZES}),
            ("sides", "Surfaces", "front", {"Fronts only": "front", "Backs only": "back",
                "Double-sided · flip on long edge": "long", "Double-sided · flip on short edge": "short"}),
            ("finish", "Artwork", "digital", {"Simulated foil": "digital", "Base artwork": "base"}),
            ("bleed", "Include bleed", True, None),
            ("marks", "Draw crop marks", True, None),
        ])

    def print_native(self):
        options = self.print_options()
        if options is None:
            return
        cards = self.data["cards"] if options.pop("scope") == "collection" else [self.card]
        try:
            if print_with_dialog(self, self.data, cards, **options, tilt=self.foil_tilt.value()):
                self.statusBar().showMessage("Card sheets sent to the selected printer.", 7000)
        except (ValueError, OSError) as exc:
            self.error(exc)

    def print_cards(self):
        options = self.print_options()
        if options is None:
            return
        cards = self.data["cards"] if options.pop("scope") == "collection" else [self.card]
        name, _ = QFileDialog.getSaveFileName(self, "Save Print-ready PDF", "", "PDF (*.pdf)")
        if not name:
            return
        try:
            print_pdf(self.suffix(name, ".pdf"), self.data, cards, **options,
                      tilt=self.foil_tilt.value())
            self.statusBar().showMessage("Print-ready PDF saved. Print at Actual size (100%).", 7000)
        except (ValueError, OSError) as exc:
            self.error(exc)

    def closeEvent(self, event):
        if self.confirm_discard():
            event.accept()
        else:
            event.ignore()


def main():
    app = QApplication([])
    app.setApplicationName("DeckArchWizard")
    from .branding import app_icon
    app.setWindowIcon(app_icon())
    app.setStyle("Fusion")
    editor = Editor(user_settings())
    editor.show()
    return app.exec()
