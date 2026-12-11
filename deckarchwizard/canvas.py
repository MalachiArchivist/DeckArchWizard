"""Millimeter-based canvas with zoom, hit testing and drag transactions."""
from copy import deepcopy

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from .render import card_rect, draw, rect, transform


class Canvas(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.zoom = 1
        self.drag = None
        self.pan = QPointF()
        self.pan_start = None
        self.setMinimumSize(280, 260)

    def coordinates(self):
        bounds = card_rect(self.editor.data)
        scale = min((self.width() - 44) / bounds.width(),
                    (self.height() - 44) / bounds.height()) * self.zoom
        return scale, QPointF((self.width() - bounds.width() * scale) / 2,
                              (self.height() - bounds.height() * scale) / 2) + self.pan

    def point(self, event):
        scale, origin = self.coordinates()
        return (event.position() - origin) / scale

    def paintEvent(self, event):
        editor = self.editor
        with QPainter(self) as painter:
            stage = QRadialGradient(self.rect().center(), max(self.width(), self.height()) * 0.64)
            stage.setColorAt(0, QColor(editor.appearance.stage_center))
            stage.setColorAt(1, QColor(editor.appearance.stage_edge))
            painter.fillRect(self.rect(), stage)
            painter.setClipRect(self.rect())
            scale, origin = self.coordinates()
            bounds = card_rect(editor.data)
            footprint = QRectF(origin.x(), origin.y(), bounds.width() * scale, bounds.height() * scale)
            for spread, opacity in ((10, 24), (7, 28), (4, 38), (2, 62)):
                painter.fillRect(footprint.translated(0, 4).adjusted(-spread, -spread, spread, spread),
                                 QColor(0, 0, 0, opacity))
            painter.setPen(QPen(QColor(editor.appearance.stage_trim), 1))
            painter.drawRect(footprint.adjusted(-1, -1, 1, 1))
            painter.translate(origin)
            painter.scale(scale, scale)
            painter.save()
            card = dict(editor.card, layouts={}, preset="") if editor.template_mode else editor.card
            draw(painter, editor.data, card, editor.definition, editor.side,
                 placeholders=not editor.preview, tilt=editor.preview_tilt)
            painter.restore()
            if editor.preview:
                return
            if editor.grid:
                painter.setPen(QPen(QColor("#799ca878"), 0))
                for x in range(5, int(bounds.width()), 5):
                    painter.drawLine(QPointF(x, 0), QPointF(x, bounds.height()))
                for y in range(5, int(bounds.height()), 5):
                    painter.drawLine(QPointF(0, y), QPointF(bounds.width(), y))
                safe = editor.data["format"]["safe"] * 25.4
                painter.setPen(QPen(QColor("#a7b5d6"), 0, Qt.PenStyle.DashLine))
                painter.drawRect(bounds.adjusted(safe, safe, -safe, -safe))
            item = editor.selected
            if item and item["visible"]:
                painter.setTransform(transform(item), True)
                painter.setPen(QPen(QColor("#78c9ff"), 0))
                painter.drawRect(rect(item))
                if not item["locked"]:
                    painter.fillRect(self.handle(item), QColor("#78c9ff"))

    def handle(self, item):
        scale, _ = self.coordinates()
        radius = 4 / scale
        corner = rect(item).bottomRight()
        return QRectF(corner.x() - radius, corner.y() - radius, 2 * radius, 2 * radius)

    def mousePressEvent(self, event):
        editor = self.editor
        if event.button() == Qt.MouseButton.MiddleButton:
            self.pan_start = event.position() - self.pan
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if event.button() != Qt.MouseButton.LeftButton or editor.preview:
            return
        point = self.point(event)
        selected = editor.selected
        resize = False
        if selected and selected["visible"] and not selected["locked"]:
            local = transform(selected).inverted()[0].map(point)
            resize = self.handle(selected).contains(local)
        if not resize:
            selected = next((item for item in reversed(editor.items) if item["visible"]
                             and not item["locked"]
                             and rect(item).contains(transform(item).inverted()[0].map(point))), None)
        editor.select(selected["id"] if selected else None)
        if selected:
            self.drag = point, deepcopy(selected), resize, deepcopy(editor.data)

    def mouseMoveEvent(self, event):
        if self.pan_start is not None:
            self.pan = event.position() - self.pan_start
            self.update()
            return
        if not self.drag:
            return
        start, original, resize, _ = self.drag
        point = self.point(event)
        delta = point - start
        editor = self.editor
        step = 5 if editor.snap else 0.01

        def snap(value):
            return round(value / step) * step

        item = dict(original)
        if resize:
            inverse = transform(original).inverted()[0]
            local = inverse.map(point) - inverse.map(start)
            item["w"] = max(0.5, snap(original["w"] + local.x()))
            item["h"] = max(0.5, snap(original["h"] + local.y()))
            shift = rect(item).center() - rect(original).center()
            rotated = transform(original).map(rect(original).center() + shift) - rect(original).center()
            item["x"] += rotated.x() - shift.x()
            item["y"] += rotated.y() - shift.y()
        else:
            item["x"] = snap(original["x"] + delta.x())
            item["y"] = snap(original["y"] + delta.y())
        editor.replace(item)
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            self.pan_start = None
            self.unsetCursor()
        if self.drag and event.button() == Qt.MouseButton.LeftButton:
            before = self.drag[-1]
            self.drag = None
            self.editor.record(before)
