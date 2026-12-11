import os
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from deckarchwizard import model
from deckarchwizard.editor import Editor
from deckarchwizard.render import export_png, import_image
from deckarchwizard.starters import starters


class ProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.data = model.project(starters())
        self.card = self.data["cards"][0]
        self.definition = self.data["templates"][0]

    def test_template_inheritance_and_stable_values(self):
        definition = self.definition
        field = definition["fields"][0]
        self.card["values"][field["id"]] = "Sample"
        field["name"] = "Renamed"
        layers = deepcopy(definition["front"])
        layers[0]["opacity"] = 62
        model.set_layout(self.card, definition, "front", layers)
        definition["front"][0]["fill"] = "#ffccaa"
        result = model.layout(self.card, definition, "front")[0]
        self.assertEqual(result["opacity"], 62)
        self.assertEqual(result["fill"], "#ffccaa")
        self.assertEqual(model.field_value(self.card, field), "Sample")
        model.validate(self.data)

    def test_round_trip_embedded_image_and_failed_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "asset.png"
            Image.new("RGBA", (4, 3), "red").save(image)
            key = model.uid()
            self.data["assets"][key] = import_image(image)
            self.card["values"][self.definition["fields"][2]["id"]] = key
            path = Path(directory) / "project.deckarch"
            model.save(path, self.data)
            image.unlink()
            self.assertEqual(model.load(path), self.data)
            self.data["version"] = 99
            with self.assertRaisesRegex(ValueError, "version"):
                model.save(path, self.data)
            self.assertEqual(model.load(path)["version"], model.VERSION)

    def test_codes_and_bindings(self):
        self.assertTrue(model.issues(self.data, self.card, self.definition))
        another = model.add_card(self.data, self.definition["id"])
        another["code"] = "card-s01-001"
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            model.validate(self.data)
        self.definition["front"][0]["binding"] = "missing"
        self.assertTrue(any("Invalid front binding" in issue for issue in
                            model.issues(self.data, self.card, self.definition)))

    def test_trimmed_front_and_bleed_back(self):
        with tempfile.TemporaryDirectory() as directory:
            for side, bleed, size in (("front", False, (750, 1050)),
                                      ("back", True, (825, 1125))):
                path = Path(directory) / f"{side}.png"
                export_png(path, self.data, self.card, self.definition, side, bleed)
                with Image.open(path) as image:
                    self.assertEqual(image.size, size)
                    self.assertAlmostEqual(image.info["dpi"][0], 300, places=1)
                    self.assertEqual(image.getpixel((0, 0))[3], 255)

    def test_canvas_drag_undo_redo_and_surface_switch(self):
        editor = Editor()
        editor.show()
        self.app.processEvents()
        editor.kind_picker.setCurrentText("Shape")
        editor.add_element()
        layer_id = editor.selection
        before = editor.selected["x"]
        scale, origin = editor.canvas.coordinates()
        position = QPoint(
            round(origin.x() + (before + 2) * scale),
            round(origin.y() + (editor.selected["y"] + 2) * scale))
        target = position + QPoint(round(8 * scale), 0)
        QTest.mousePress(editor.canvas, Qt.MouseButton.LeftButton, pos=position)
        QTest.mouseMove(editor.canvas, target)
        QTest.mouseRelease(editor.canvas, Qt.MouseButton.LeftButton, pos=target)
        self.assertEqual(editor.selection, layer_id)
        self.assertAlmostEqual(editor.selected["x"], before + 8, delta=0.3)
        editor.undo()
        self.assertEqual(editor.selected["x"], before)
        editor.redo()
        self.assertGreater(editor.selected["x"], before)
        editor.side_picker.setCurrentText("Back")
        self.assertNotIn(layer_id, [layer["id"] for layer in editor.items])
        editor.saved = deepcopy(editor.data)
        editor.close()

    def test_shared_editor_preserves_per_card_overrides(self):
        editor = Editor()
        base = editor.definition["front"][3]
        identifier = base["id"]
        editor.select(identifier)
        editor.replace(dict(editor.selected, opacity=70))
        editor.edit_template.setChecked(True)
        editor.select(identifier)
        self.assertEqual(editor.selected["opacity"], 100)
        editor.replace(dict(editor.selected, fill="#103030"))
        editor.edit_template.setChecked(False)
        editor.select(identifier)
        self.assertEqual(editor.selected["opacity"], 70)
        self.assertEqual(editor.selected["fill"], "#103030")
        editor.saved = deepcopy(editor.data)
        editor.close()

    def test_foil_png_mask_matches_layer_coverage(self):
        definition = self.data["templates"][2]
        self.card["template"] = definition["id"]
        config = {"profile": "Holographic", "intensity": 100}
        definition["front"] = [
            model.element("Shape", 10, 10, 30, 30, fill="#202020", thickness=0, radius=0, foil=config),
            model.element("Shape", 20, 20, 10, 10, fill="#000000", thickness=0, radius=0),
        ]
        with tempfile.TemporaryDirectory() as directory:
            pixels = {}
            for finish, tilt in (("digital", 0), ("digital", 80), ("base", 0), ("mask", 0)):
                path = Path(directory) / f"{finish}-{tilt}.png"
                export_png(path, self.data, self.card, definition, "front", finish=finish, tilt=tilt)
                with Image.open(path) as image:
                    self.assertEqual(image.size, (750, 1050))
                    pixels[finish, tilt] = [image.getpixel((int(mm * 300 / 25.4),) * 2)
                                            for mm in (5, 15, 25)]
                    if finish == "mask":
                        self.assertEqual(image.mode, "L")
            self.assertEqual(pixels["mask", 0], [0, 255, 0])
            self.assertNotEqual(pixels["digital", 0][1], pixels["base", 0][1])
            self.assertNotEqual(pixels["digital", 0][1], pixels["digital", 80][1])
            self.assertEqual(pixels["digital", 0][2], pixels["base", 0][2])

    def test_foil_persistence_and_override_validation(self):
        layer = self.definition["back"][1]
        layer["foil"] = {"profile": "Metallic Gold"}
        other = model.add_card(self.data, self.definition["id"])
        items = deepcopy(self.definition["back"])
        items[1]["foil"] = {"profile": "Metallic Silver", "intensity": 35}
        model.set_layout(other, self.definition, "back", items)
        layer["foil"]["profile"] = "Aurora"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "foil.deckarch"
            model.save(path, self.data)
            reopened = model.load(path)
        self.assertEqual(model.layout(reopened["cards"][0], reopened["templates"][0], "back")[1]
                         ["foil"]["profile"], "Aurora")
        self.assertEqual(model.layout(reopened["cards"][1], reopened["templates"][0], "back")[1]
                         ["foil"]["profile"], "Metallic Silver")
        layer["foil"]["intensity"] = 101
        with self.assertRaisesRegex(ValueError, "foil"):
            model.validate(self.data)

    def test_duplex_print_coordinates_and_pdf_pages(self):
        import re

        from deckarchwizard.printing import back_slot, print_pdf, sheet_slots

        page_width, page_height = 215.9, 279.4
        width, height = 63.5, 88.9
        slots = sheet_slots(page_width, page_height, width, height, bleed=3.175)
        self.assertEqual(len(slots), 4)
        x, y = slots[0]
        long_x, long_y = back_slot(x, y, page_width, page_height, width, height, "long")
        short_x, short_y = back_slot(x, y, page_width, page_height, width, height, "short")
        self.assertAlmostEqual(x + long_x + width, page_width)
        self.assertAlmostEqual(y + short_y + height, page_height)
        self.assertEqual((long_y, short_x), (y, x))
        self.definition["front"][3]["foil"] = {"profile": "Prismatic", "pattern": "Brushed"}
        for _ in range(len(slots)):
            model.add_card(self.data, self.definition["id"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cards.pdf"
            print_pdf(path, self.data, self.data["cards"], paper="US Letter", sides="long",
                      finish="digital", bleed=True, marks=True)
            content = path.read_bytes()
            self.assertTrue(content.startswith(b"%PDF-"))
            self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", content)), 4)
            self.assertRegex(content, rb"/MediaBox\s*\[0\s+0\s+612\S*\s+792\S*\s*\]")



    def test_bound_artwork_assignment_and_undo(self):
        editor = Editor()
        try:
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "art.png"
                Image.new("RGBA", (8, 8), "red").save(path)
                key = model.uid()
                editor.data["assets"][key] = import_image(path)
                image = next(item for item in editor.items
                             if item["kind"] == "Image" and item["binding"])
                editor.select(image["id"])
                field = next(f for f in editor.definition["fields"]
                             if f["id"] == image["binding"])
                before = model.field_value(editor.card, field)
                self.assertTrue(editor.change(lambda: editor.apply_element_properties(
                    editor.selected, {"text": key})))
                self.assertEqual(model.field_value(editor.card, field), key)
                editor.undo()
                self.assertEqual(model.field_value(editor.card, field), before)
                editor.redo()
                self.assertEqual(model.field_value(editor.card, field), key)
                editor.edit_template.setChecked(True)
                editor.select(image["id"])
                self.assertTrue(editor.change(lambda: editor.apply_element_properties(
                    editor.selected, {"text": key})))
                field = next(f for f in editor.definition["fields"]
                             if f["id"] == image["binding"])
                self.assertEqual(field["default"], key)
        finally:
            editor.saved = deepcopy(editor.data)
            editor.close()

    def test_direct_alignment_controls(self):
        editor = Editor()
        try:
            editor.kind_picker.setCurrentText("Shape")
            editor.add_element()
            self.assertEqual(len(editor.alignment_buttons), 6)
            editor.alignment_buttons[0].click()
            self.assertAlmostEqual(editor.selected["x"], 0)
            editor.alignment_buttons[3].click()
            self.assertAlmostEqual(editor.selected["y"], 0)
            editor.toggle_layer("locked")
            self.assertTrue(all(not button.isEnabled() for button in editor.alignment_buttons))
        finally:
            editor.saved = deepcopy(editor.data)
            editor.close()


    def test_bound_text_and_numeric_properties(self):
        editor = Editor()
        try:
            for name, entered, expected in (
                ("Sources", "Example reference", "Example reference"),
                ("Measured statistic", "12.5", 12.5),
            ):
                field = next(f for f in editor.definition["fields"] if f["name"] == name)
                item = next(i for i in editor.items if i["binding"] == field["id"])
                editor.select(item["id"])
                self.assertTrue(editor.change(lambda: editor.apply_element_properties(
                    editor.selected, {"text": entered})))
                self.assertEqual(editor.element_content(editor.selected), expected)
                self.assertEqual(editor.card["values"][field["id"]], expected)
                self.assertEqual(editor.selected["text"], item["text"])
                editor.undo()
                self.assertEqual(editor.element_content(editor.selected), field["default"])
                editor.redo()
                self.assertEqual(editor.element_content(editor.selected), expected)
        finally:
            editor.saved = deepcopy(editor.data)
            editor.close()

    def test_geometry_edit_preserves_inherited_value(self):
        editor = Editor()
        try:
            field = next(f for f in editor.definition["fields"] if f["name"] == "Sources")
            item = next(i for i in editor.items if i["binding"] == field["id"])
            editor.select(item["id"])
            self.assertTrue(editor.change(lambda: editor.apply_element_properties(
                editor.selected, {"x": 9})))
            self.assertNotIn(field["id"], editor.card["values"])
            field["default"] = "New shared reference"
            self.assertEqual(editor.element_content(editor.selected), "New shared reference")
        finally:
            editor.saved = deepcopy(editor.data)
            editor.close()


    def test_guided_stat_creation_is_atomic(self):
        editor = Editor()
        try:
            before = deepcopy(editor.data)
            editor.kind_picker.setCurrentText("Statistic")
            editor.add_element({"source": "new", "name": "Defense",
                                "field_kind": "number", "value": "7", "path": None})
            field = next(f for f in editor.definition["fields"] if f["name"] == "Defense")
            self.assertEqual(editor.selected["binding"], field["id"])
            self.assertEqual(editor.card["values"][field["id"]], 7)
            editor.undo()
            self.assertEqual(editor.data, before)
            editor.redo()
            self.assertEqual(editor.card["values"][field["id"]], 7)
        finally:
            editor.saved = deepcopy(editor.data)
            editor.close()

    def test_guided_existing_binding_preserves_value(self):
        editor = Editor()
        try:
            field = next(f for f in editor.definition["fields"] if f["name"] == "Sources")
            editor.card["values"][field["id"]] = "Existing reference"
            editor.kind_picker.setCurrentText("Text")
            editor.add_element({"source": field["id"], "name": "", "field_kind": "text",
                                "value": "", "path": None})
            self.assertEqual(editor.selected["binding"], field["id"])
            self.assertEqual(editor.element_content(editor.selected), "Existing reference")
        finally:
            editor.saved = deepcopy(editor.data)
            editor.close()

    def test_starter_template_layouts(self):
        templates = starters()
        self.assertEqual(len(templates), 6)
        self.assertEqual(len({t["name"] for t in templates}), 6)
        for definition in templates:
            with self.subTest(template=definition["name"]):
                data = model.project([definition])
                model.validate(data)
                fields = {f["id"] for f in definition["fields"]}
                for layer in definition["front"]:
                    self.assertGreaterEqual(layer["x"], 0)
                    self.assertGreaterEqual(layer["y"], 0)
                    self.assertLessEqual(layer["x"] + layer["w"], 63.50001)
                    self.assertLessEqual(layer["y"] + layer["h"], 88.90001)
                    self.assertTrue(not layer["binding"] or layer["binding"] in fields)


    def test_background_colors_and_inheritance(self):
        editor = Editor()
        try:
            original = deepcopy(editor.data)
            self.assertTrue(editor.set_background("#261c38", "#624075"))
            self.assertEqual(editor.background_layer()["fill"], "#261c38")
            self.assertEqual(editor.background_layer()["gradient"], "#624075")
            self.assertEqual(editor.definition["front"][0]["fill"], "")
            editor.undo()
            self.assertEqual(editor.data, original)
            editor.redo()
            self.assertEqual(editor.background_layer()["fill"], "#261c38")
            editor.side_picker.setCurrentText("Back")
            self.assertNotEqual(editor.background_layer()["fill"], "#261c38")
            editor.edit_template.setChecked(True)
            self.assertTrue(editor.set_background("#142b39"))
            editor.edit_template.setChecked(False)
            self.assertEqual(editor.background_layer()["fill"], "#142b39")
            editor.add_card()
            self.assertEqual(editor.background_layer()["fill"], "#142b39")
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "background.deckarch"
                model.save(path, editor.data)
                self.assertEqual(model.load(path), editor.data)
        finally:
            editor.saved = deepcopy(editor.data)
            editor.close()
