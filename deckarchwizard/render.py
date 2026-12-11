"""Shared Qt painter for the interactive canvas and production output."""
import base64
import io
import os
import tempfile
from functools import lru_cache
from math import ceil, hypot, sqrt, cos, sin, pi
from pathlib import Path

from PIL import Image, ImageOps
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPen, QTransform, QPolygonF

from . import foil
from .model import PRESETS, card_code, field_value, layout

MM_PER_INCH = 25.4


def rect(item):
    return QRectF(item["x"], item["y"], item["w"], item["h"])


def transform(item):
    center = rect(item).center()
    return QTransform().translate(center.x(), center.y()).rotate(item["rotation"]).translate(
        -center.x(), -center.y())


def card_rect(data):
    fmt = data["format"]
    return QRectF(0, 0, fmt["width"] * MM_PER_INCH, fmt["height"] * MM_PER_INCH)


def import_image(path):
    with Image.open(path) as image:
        converted = ImageOps.exif_transpose(image).convert("RGBA")
        buffer = io.BytesIO()
        converted.save(buffer, format="PNG")
    return dict(name=Path(path).name, png=base64.b64encode(buffer.getvalue()).decode("ascii"))


def draw(painter, data, card, definition, side, *, placeholders=False, bleed=0,
         finish="digital", tilt=0):
    background, panel, accent, ink = PRESETS[card["preset"] or definition["preset"]]
    bounds = card_rect(data)
    painter.setRenderHints(QPainter.RenderHint.Antialiasing |
                           QPainter.RenderHint.SmoothPixmapTransform |
                           QPainter.RenderHint.TextAntialiasing)
    painter.setClipRect(bounds.adjusted(-bleed, -bleed, bleed, bleed), Qt.ClipOperation.IntersectClip)
    if finish != "mask":
        painter.fillRect(bounds.adjusted(-bleed, -bleed, bleed, bleed), QColor(background))
    fields = {field["id"]: field for field in definition["fields"]}
    palette = (background, panel, accent, ink)
    for item in layout(card, definition, side):
        if not item["visible"] or not item["opacity"]:
            continue
        painter.save()
        try:
            painter.setTransform(transform(item), True)
            painter.setOpacity(item["opacity"] / 100)
            stroke = item["thickness"]
            bounds = rect(item).adjusted(-stroke, -stroke, stroke, stroke)
            painter.setClipRect(bounds, Qt.ClipOperation.IntersectClip)
            bound_field = fields.get(item["binding"])
            coating = foil.settings(item)
            enabled = coating["profile"] != "None"
            if finish == "mask" or (finish == "digital" and enabled and coating["intensity"]):
                draw_coated_layer(painter, bounds, item, data, card, bound_field, palette,
                                  placeholders, coating, tilt, finish == "mask")
            else:
                draw_element(painter, item, data, card, bound_field, palette, placeholders)
        finally:
            painter.restore()


def draw_coated_layer(painter, bounds, item, data, card, definition, palette,
                      placeholders, coating, tilt, mask):
    section = bounds.intersected(painter.clipBoundingRect())
    if section.isEmpty():
        return
    device = painter.deviceTransform()
    scale = hypot(device.m11(), device.m12())
    # Rasterize at output resolution, bounded for highly zoomed or oversized layers.
    scale = min(scale, sqrt(32_000_000 / (section.width() * section.height())),
                16000 / max(section.width(), section.height()))
    width = max(1, ceil(section.width() * scale))
    height = max(1, ceil(section.height() * scale))
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    if image.isNull():
        raise ValueError("Could not allocate foil rendering buffer.")
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as layer:
        layer.setRenderHints(painter.renderHints())
        layer.scale(width / section.width(), height / section.height())
        layer.translate(-section.left(), -section.top())
        layer.save()
        draw_element(layer, item, data, card, definition, palette, placeholders)
        layer.restore()
        if mask:
            layer.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            layer.fillRect(section, Qt.GlobalColor.white)
        else:
            foil.apply(layer, bounds, coating, tilt)
    if mask and coating["profile"] == "None":
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
    painter.drawImage(section, image)


@lru_cache(maxsize=4)
def decode_image(png):
    return QImage.fromData(base64.b64decode(png), "PNG")


def draw_shape(painter, bounds, item):
    shape = item.get("shape", "Rounded rectangle")
    if shape in ("Square", "Circle"):
        side = min(bounds.width(), bounds.height())
        square = QRectF(0, 0, side, side)
        square.moveCenter(bounds.center())
        if shape == "Circle":
            painter.drawEllipse(square)
        else:
            painter.drawRect(square)
    elif shape == "Rectangle":
        painter.drawRect(bounds)
    elif shape == "Ellipse":
        painter.drawEllipse(bounds)
    elif shape == "Rounded rectangle":
        painter.drawRoundedRect(bounds, item["radius"], item["radius"])
    else:
        if shape == "Shield":
            coordinates = [(-1,-1), (1,-1), (1,0.2), (0,1), (-1,0.2)]
        else:
            count = {"Triangle": 3, "Diamond": 4, "Pentagon": 5,
                     "Hexagon": 6, "Star": 10}[shape]
            coordinates = []
            for index in range(count):
                angle = -pi / 2 + 2 * pi * index / count
                radius = 0.43 if shape == "Star" and index % 2 else 1
                coordinates.append((cos(angle)*radius, sin(angle)*radius))
        center = bounds.center()
        painter.drawPolygon(QPolygonF([QPointF(center.x()+x*bounds.width()/2,
                                               center.y()+y*bounds.height()/2)
                                      for x,y in coordinates]))


def draw_element(painter, item, data, card, definition, palette, placeholders):
    bounds = rect(item)
    background, panel, accent, ink = palette
    kind = item["kind"]
    value = field_value(card, definition) if definition else item["text"]
    if kind == "Card code":
        value = card_code(data, card)
    elif kind not in ("Image", "Icon") and isinstance(value, str):
        value = value.replace("{collection}", data["collection"]["name"])
    stroke = QColor(item["stroke"] or accent)
    fill = QColor(item["fill"] or (background if kind == "Background" else panel))
    painter.setPen(QPen(stroke, item["thickness"]) if item["thickness"] else Qt.PenStyle.NoPen)
    if kind in ("Shape", "Frame", "Border", "Background", "Stat bar"):
        if item["gradient"]:
            gradient = QLinearGradient(bounds.topLeft(), bounds.bottomRight())
            gradient.setColorAt(0, fill)
            gradient.setColorAt(1, QColor(item["gradient"]))
            painter.setBrush(gradient)
        elif kind not in ("Frame", "Border") or item["fill"]:
            painter.setBrush(fill)
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
        draw_shape(painter, bounds, item)
        if kind == "Stat bar":
            try:
                fraction = min(100, max(0, float(value))) / 100
            except (TypeError, ValueError):
                fraction = 0
            painter.fillRect(QRectF(bounds.x(), bounds.y(), bounds.width() * fraction,
                                    bounds.height()), stroke)
        return
    if kind == "Divider":
        painter.drawLine(QPointF(bounds.left(), bounds.center().y()),
                         QPointF(bounds.right(), bounds.center().y()))
        return
    if kind in ("Image", "Icon"):
        asset = data["assets"].get(value) if isinstance(value, str) else None
        if asset:
            image = decode_image(asset["png"])
            if not image.isNull():
                ratio = min(bounds.width() / image.width(), bounds.height() / image.height())
                target = QRectF(0, 0, image.width() * ratio, image.height() * ratio)
                target.moveCenter(bounds.center())
                painter.drawImage(target, image)
                return
        if not placeholders:
            return
        value = definition["name"] if definition else "Choose image in Properties"
    elif definition and value == "" and placeholders:
        value = definition["name"]
    elif definition and kind in ("Key-value", "Statistic") and value != "":
        value = f'{definition["name"]}  {value:g}' if isinstance(value, (int, float)) else f'{definition["name"]}  {value}'
    if value == "":
        return
    if kind in ("Table", "Repeating"):
        draw_rows(painter, bounds, item, str(value), panel, stroke, ink, kind == "Table")
        return
    if kind == "Description" and (item["fill"] or item["stroke"] or item["gradient"]):
        painter.setBrush(fill if item["fill"] else Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(bounds, item["radius"], item["radius"])
        bounds = bounds.adjusted(0.7, 0.5, -0.7, -0.5)
    painter.setPen(QColor(item["color"] or ink))
    # Use a high-resolution local text coordinate system for fractional sizes.
    painter.translate(bounds.topLeft())
    painter.scale(0.01, 0.01)
    font = QFont(item["font"])
    font.setItalic(item["italic"])
    font.setBold(item.get("bold", False))
    font.setUnderline(item.get("underline", False))
    horizontal = {"left": Qt.AlignmentFlag.AlignLeft, "center": Qt.AlignmentFlag.AlignHCenter,
                  "right": Qt.AlignmentFlag.AlignRight}
    vertical = {"top": Qt.AlignmentFlag.AlignTop, "middle": Qt.AlignmentFlag.AlignVCenter,
                "bottom": Qt.AlignmentFlag.AlignBottom}
    flags = horizontal.get(item.get("text_align"), Qt.AlignmentFlag.AlignHCenter
                           if kind in ("Image", "Icon") else Qt.AlignmentFlag.AlignLeft)
    flags |= vertical.get(item.get("vertical_align"), Qt.AlignmentFlag.AlignVCenter
                          if kind in ("Image", "Icon") else Qt.AlignmentFlag.AlignTop)
    flags = int(flags | Qt.TextFlag.TextWordWrap)
    area = QRectF(0, 0, bounds.width() * 100, bounds.height() * 100)
    text = str(value)
    font.setPixelSize(fitted_font_size(font, area, text, flags, item))
    painter.setFont(font)
    painter.drawText(area, flags, text)


def fitted_font_size(font, area, text, flags, item):
    """Find the largest fitting font in hundredths of a millimeter."""
    high = max(1, round(item["size"] * 100))
    if item.get("text_fit", "shrink") != "shrink":
        return high
    low = min(high, max(1, round(item.get("min_size", 1.4) * 100)))
    best = low
    while low <= high:
        mid = (low + high) // 2
        font.setPixelSize(mid)
        metrics = QFontMetricsF(font)
        measured = metrics.boundingRect(area, flags, text)
        if measured.width() <= area.width() + 0.01 and measured.height() <= area.height() + 0.01:
            best = mid
            low = mid + 1
        else:
            high = mid - 1
    return best


def draw_rows(painter, bounds, item, value, panel, stroke, ink, table):
    rows = value.splitlines()
    height = max(item["size"] * 1.45, 1)
    for row_index, row in enumerate(rows):
        top = bounds.top() + height * row_index
        if top >= bounds.bottom():
            break
        columns = row.split("|") if table else [row]
        width = bounds.width() / len(columns)
        for column, text in enumerate(columns):
            cell = QRectF(bounds.left() + column * width, top, width, height)
            painter.fillRect(cell, QColor(item["fill"] or panel))
            painter.setPen(QPen(stroke, item["thickness"]))
            painter.drawRect(cell)
            painter.save()
            painter.setClipRect(cell, Qt.ClipOperation.IntersectClip)
            painter.translate(cell.topLeft())
            painter.scale(0.01, 0.01)
            font = QFont(item["font"])
            font.setPixelSize(max(1, round(item["size"] * 100)))
            font.setItalic(item["italic"])
            painter.setFont(font)
            painter.setPen(QColor(item["color"] or ink))
            painter.drawText(QRectF(40, 0, width * 100 - 80, height * 100),
                             int(Qt.AlignmentFlag.AlignVCenter), text.strip())
            painter.restore()


def export_png(path, data, card, definition, side, include_bleed=False, *, finish="digital", tilt=0):
    if finish not in ("digital", "base", "mask"):
        raise ValueError("Unknown PNG output type.")
    fmt = data["format"]
    dpi = fmt["dpi"]
    bleed = fmt["bleed"] if include_bleed else 0
    width = round((fmt["width"] + 2 * bleed) * dpi)
    height = round((fmt["height"] + 2 * bleed) * dpi)
    if width * height > 40_000_000:
        raise ValueError("The export exceeds 40 million pixels. Reduce the size or DPI.")
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    if image.isNull():
        raise ValueError("Could not allocate the export image.")
    image.fill(Qt.GlobalColor.transparent)
    image.setDotsPerMeterX(round(dpi / 0.0254))
    image.setDotsPerMeterY(round(dpi / 0.0254))
    painter = QPainter(image)
    try:
        painter.scale(dpi / MM_PER_INCH, dpi / MM_PER_INCH)
        painter.translate(bleed * MM_PER_INCH, bleed * MM_PER_INCH)
        draw(painter, data, card, definition, side, bleed=bleed * MM_PER_INCH,
             finish=finish, tilt=tilt)
        if finish == "mask":
            painter.resetTransform()
            painter.setClipping(False)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOver)
            painter.fillRect(image.rect(), Qt.GlobalColor.black)
    finally:
        painter.end()
    if finish == "mask":
        image = image.convertToFormat(QImage.Format.Format_Grayscale8)
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        if not image.save(str(temporary), "PNG"):
            raise OSError("Could not write the PNG image.")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
