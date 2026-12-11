"""Versioned, portable project data and collection operations."""
import base64
import binascii
import json
import math
import os
import string
import tempfile
import io
from PIL import Image
from pathlib import Path
from uuid import uuid4

from .foil import valid as valid_foil

VERSION = 1
SURFACES = ("front", "back")
SHAPES = ("Rounded rectangle", "Rectangle", "Square", "Circle", "Ellipse", "Triangle", "Diamond", "Pentagon", "Hexagon", "Star", "Shield")
FIELD_TYPES = ("text", "multiline", "number", "key-value", "image")
KINDS = ("Text", "Image", "Shape", "Background", "Border", "Frame", "Key-value",
         "Statistic", "Description", "Table", "Icon", "Divider", "Stat bar",
         "Card code", "Repeating")
PRESETS = {
    "Scientific Archive": ("#122728", "#203d3b", "#87cbb8", "#effbf3"),
    "Ornate Fantasy": ("#241827", "#412841", "#d7ac75", "#fff1dc"),
    "Dark Collector": ("#141721", "#262b3b", "#a5aef1", "#f3f4ff"),
    "Minimal Modern": ("#e9ecec", "#ffffff", "#486366", "#182628"),
    "Metallic Inspired": ("#282420", "#433a2b", "#e0bd79", "#fff5df"),
}


def uid():
    return uuid4().hex


def field(name, kind="text", default="", required=False):
    return dict(id=uid(), name=name, kind=kind, default=default, required=required)


def element(kind, x=10, y=10, w=40, h=12, **properties):
    return dict(dict(id=uid(), kind=kind, x=x, y=y, w=w, h=h, rotation=0,
                     opacity=100, visible=True, locked=False, binding="", text="",
                     fill="", stroke="", color="", thickness=0.35, radius=1.3,
                     font="Segoe UI", size=3.5, italic=False, gradient=""), **properties)


def template(name, *, preset="Scientific Archive", fields=None, front=None, back=None):
    return dict(id=uid(), name=name, preset=preset, fields=fields or [],
                front=front or [], back=back or [])


def project(templates):
    result = dict(version=VERSION, format=dict(width=2.5, height=3.5, dpi=300,
                  bleed=0.125, safe=0.125), collection=dict(id=uid(), name="Untitled collection",
                  prefix="CARD", series="S01", pattern="{prefix}-{series}-{number:03d}",
                  next_number=1, required=[]), templates=templates, cards=[], assets={})
    add_card(result, templates[0]["id"])
    return result


def add_card(data, template_id):
    number = data["collection"]["next_number"]
    card = dict(id=uid(), collection=data["collection"]["id"], number=number,
                template=template_id, code="", revision=1, variant="", external={},
                values={}, layouts={}, preset="")
    data["cards"].append(card)
    try:
        unique_codes(data)
    except ValueError:
        data["cards"].pop()
        raise
    data["collection"]["next_number"] += 1
    return card


def card_code(data, card):
    collection = data["collection"]
    args = dict(prefix=collection["prefix"], series=collection["series"],
                number=card["number"], revision=card["revision"], variant=card["variant"])
    try:
        for _, key, spec, conversion in string.Formatter().parse(collection["pattern"]):
            allowed = {"", "d", *("0" + str(n) + "d" for n in range(1, 13))}
            if key is not None and (key not in args or conversion or spec not in allowed):
                raise ValueError("Unsupported component or width in card code pattern.")
        rendered = collection["pattern"].format(**args)
    except (ValueError, KeyError) as exc:
        raise ValueError(f"Invalid card code pattern: {exc}") from exc
    code = card["code"].strip() or rendered
    if not code.strip():
        raise ValueError("Card code cannot be empty.")
    return code


def unique_codes(data):
    codes = [card_code(data, card).casefold() for card in data["cards"]]
    if len(codes) != len(set(codes)):
        raise ValueError("Duplicate collector codes.")


def layout(card, template_data, surface):
    base = template_data[surface]
    overrides = card["layouts"].get(surface)
    if overrides is None:
        return base
    changes = overrides["changes"]
    available = {item["id"]: dict(item, **changes.get(item["id"], {})) for item in base
                 if item["id"] not in overrides["removed"]}
    available.update((item["id"], item) for item in overrides["added"])
    return [available.pop(key) for key in overrides["order"] if key in available] + list(available.values())


def set_layout(card, template_data, surface, items):
    original = {item["id"]: item for item in template_data[surface]}
    current = {item["id"]: item for item in items}
    changes = {key: {prop: value for prop, value in item.items()
                     if prop not in original[key] or value != original[key][prop]} for key, item in current.items()
               if key in original and item != original[key]}
    inherited_order = [key for key in original if key in current]
    added = [item for key, item in current.items() if key not in original]
    order = list(current) if list(current) != inherited_order + [item["id"] for item in added] else []
    card["layouts"][surface] = dict(changes=changes, added=added, order=order,
                                   removed=[key for key in original if key not in current])


def field_value(card, definition):
    return card["values"].get(definition["id"], definition["default"])


def value_valid(kind, value, assets):
    if value == "":
        return True
    if kind == "number":
        return type(value) in (float, int) and math.isfinite(value)
    if kind == "image":
        return isinstance(value, str) and value in assets
    return isinstance(value, str)


def issues(data, card, definition):
    fields = {item["id"]: item for item in definition["fields"]}
    messages = []
    for item in fields.values():
        value = field_value(card, item)
        if (item["required"] or item["id"] in data["collection"]["required"]) and (
            value == "" or isinstance(value, str) and not value.strip()
        ):
            messages.append(f'Missing required field: {item["name"]}')
        if not value_valid(item["kind"], value, data["assets"]):
            messages.append(f'Invalid value: {item["name"]}')
    for key in data["collection"]["required"]:
        if key not in fields:
            messages.append(f'Collection requires a field missing from {definition["name"]}: {key}')
    for surface in SURFACES:
        for item in layout(card, definition, surface):
            binding = item["binding"]
            if not binding:
                continue
            target = fields.get(binding)
            if target is None or (target["kind"] == "image") != (item["kind"] in ("Image", "Icon")):
                messages.append(f'Invalid {surface} binding: {item["kind"]} ({binding})')
    return list(dict.fromkeys(messages))


def validate(data):
    def require(condition, message):
        if not condition:
            raise ValueError(message)

    def shape(value, schema, label):
        require(isinstance(value, dict) and schema.keys() <= value.keys(), f"Invalid {label}.")
        for key, kind in schema.items():
            require(type(value[key]) in kind if isinstance(kind, tuple) else type(value[key]) is kind,
                    f"Invalid {label} property: {key}.")

    def indexed(items, schema, label):
        result = {}
        for item in items:
            shape(item, schema, label)
            key = item["id"]
            require(key and key not in result, f"Missing or duplicate {label} identifier.")
            result[key] = item
        return result

    def finite(value):
        return type(value) in (int, float) and math.isfinite(value)

    def check_elements(items):
        records = indexed(items, {k: type(v) for k, v in sample.items()
                                  if k not in numeric}, "element")
        for item in items:
            shape(item, {key: (int, float) for key in numeric}, "element")
            require(item["kind"] in KINDS, "Unsupported element type.")
            require(item.get("shape", "Rounded rectangle") in SHAPES, "Unsupported shape.")
            require("foil" not in item or valid_foil(item["foil"]), "Invalid element foil settings.")
            require(all(finite(item[k]) and abs(item[k]) <= 100000 for k in numeric),
                    "Invalid element geometry or appearance.")
            require(item["w"] > 0 and item["h"] > 0 and item["size"] > 0 and
                    0 <= item["opacity"] <= 100 and item["radius"] >= 0 and
                    item["thickness"] >= 0, "Invalid element dimensions or appearance.")
            if item["kind"] in ("Image", "Icon") and item["text"]:
                require(item["text"] in assets, "Element references a missing image.")
        return records

    require(isinstance(data, dict) and type(data.get("version")) is int and
            data["version"] == VERSION, "Unsupported or missing DeckArchWizard project version.")
    shape(data, dict(format=dict, collection=dict, templates=list, cards=list, assets=dict),
          "project")
    fmt = data["format"]
    shape(fmt, dict(width=(int, float), height=(int, float), dpi=int,
                    bleed=(int, float), safe=(int, float)), "card format")
    require(all(finite(v) for v in (fmt["width"], fmt["height"], fmt["bleed"], fmt["safe"])) and
            0 < fmt["width"] <= 100 and 0 < fmt["height"] <= 100 and
            1 <= fmt["dpi"] <= 2400 and 0 <= fmt["bleed"] <= 5 and
            0 <= fmt["safe"] < min(fmt["width"], fmt["height"]) / 2 and
            fmt["width"] * fmt["dpi"] >= 1 and fmt["height"] * fmt["dpi"] >= 1,
            "Invalid card format dimensions, resolution, bleed, or safe zone.")
    collection = data["collection"]
    shape(collection, dict(id=str, name=str, prefix=str, series=str, pattern=str,
                           next_number=int, required=list), "collection")
    require(collection["id"] and collection["next_number"] > 0 and
            all(isinstance(k, str) for k in collection["required"]), "Invalid collection settings.")
    assets = data["assets"]
    for key, asset in assets.items():
        require(isinstance(key, str) and key, "Invalid image identifier.")
        shape(asset, dict(name=str, png=str), "image asset")
        try:
            with Image.open(io.BytesIO(base64.b64decode(asset["png"], validate=True))) as image:
                require(image.format == "PNG", "Embedded image must be PNG.")
                image.verify()
        except (ValueError, OSError, binascii.Error, Image.DecompressionBombError) as exc:
            raise ValueError("Invalid embedded image data.") from exc
    sample = element("Text")
    numeric = {k for k, v in sample.items() if type(v) in (int, float)}
    available = indexed(data["templates"], dict(id=str, name=str, preset=str, fields=list,
                                                 front=list, back=list), "template")
    bases = {}
    for key, definition in available.items():
        require(definition["preset"] in PRESETS, "Unknown style preset.")
        fields = indexed(definition["fields"], dict(id=str, name=str, kind=str, required=bool),
                         "field")
        for item in fields.values():
            require(item["kind"] in FIELD_TYPES and "default" in item and
                    value_valid(item["kind"], item["default"], assets), "Invalid field default or type.")
        bases[key] = {side: check_elements(definition[side]) for side in SURFACES}
    cards = indexed(data["cards"], dict(id=str, number=int, collection=str, template=str,
                    code=str, revision=int, variant=str, external=dict, values=dict,
                    layouts=dict, preset=str), "card")
    require(cards, "A project must contain a card.")
    numbers = set()
    for card in cards.values():
        require(card["collection"] == collection["id"] and card["template"] in available and
                0 < card["number"] < collection["next_number"] and card["number"] not in numbers and
                card["revision"] > 0 and (not card["preset"] or card["preset"] in PRESETS),
                "Invalid card identity or template reference.")
        numbers.add(card["number"])
        for side, overrides in card["layouts"].items():
            require(side in SURFACES, "Unknown card surface.")
            shape(overrides, dict(changes=dict, removed=list, added=list, order=list), "layout overrides")
            require(all(isinstance(k, str) for k in overrides["removed"] + overrides["order"]),
                    "Invalid layer order or removed layers.")
            added = check_elements(overrides["added"])
            base = bases[card["template"]][side]
            require(not added.keys() & base.keys(), "Duplicate card and template layer identifiers.")
            for key, change in overrides["changes"].items():
                require(isinstance(change, dict) and "id" not in change and
                        "kind" not in change, "Invalid layer override.")
                merged = dict(base.get(key, element("Text")), **change)
                # A removed template layer can leave a dormant override.
                require("foil" not in change or valid_foil(change["foil"]),
                        "Invalid element foil override.")
                if key in base:
                    check_elements([merged])
            check_elements(layout(card, available[card["template"]], side))
    unique_codes(data)


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON property: {key}")
        result[key] = value
    return result


def load(path):
    def reject_constant(value):
        raise ValueError(f"Invalid JSON number: {value}")

    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"),
                          object_pairs_hook=_unique_pairs, parse_constant=reject_constant)
        validate(data)
    except (OverflowError, RecursionError) as exc:
        raise ValueError("Project contains an oversized number or deeply nested data.") from exc
    return data


def save(path, data):
    validate(data)
    path = Path(path)
    handle = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                         dir=path.parent, delete=False)
    temporary = Path(handle.name)
    try:
        with handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
