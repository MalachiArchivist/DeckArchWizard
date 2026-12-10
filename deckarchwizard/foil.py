"""Foil settings and procedural reflection for card layers."""
from math import cos, isfinite, radians, sin

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QGradient, QLinearGradient, QPainter

PROFILES = ("None", "Holographic", "Prismatic", "Aurora", "Metallic Gold", "Metallic Silver")
PATTERNS = ("Smooth", "Brushed", "Faceted")
SPECTRA = ("Full", "Warm", "Cool")
DEFAULT = dict(profile="None", intensity=58, reflectivity=70, direction=32,
               spectrum="Full", pattern="Smooth")
PALETTES = {
    "Full": ("#fd83a5", "#ffde83", "#83edc1", "#87c9ff", "#c89cff"),
    "Warm": ("#f68886", "#ffbb68", "#fff1a0", "#eb9f77", "#d98fd0"),
    "Cool": ("#94a4fa", "#8ee3fa", "#b1f5d4", "#88b5fa", "#b79ef7"),
    "Aurora": ("#83edc1", "#62c4df", "#82a4ff", "#a484f6", "#e793ce"),
    "Metallic Gold": ("#725237", "#bd9350", "#fff2bf", "#dfb366", "#a47743"),
    "Metallic Silver": ("#6d7889", "#a8b5c6", "#fbfdff", "#cad2df", "#8895a7"),
}


def settings(item):
    return {**DEFAULT, **item.get("foil", {})}


def valid(value):
    if not isinstance(value, dict):
        return False
    config = {**DEFAULT, **value}
    return (
        config["profile"] in PROFILES and config["pattern"] in PATTERNS
        and config["spectrum"] in SPECTRA
        and all(type(config[key]) in (int, float) and 0 <= config[key] <= maximum
                and isfinite(config[key]) for key, maximum in (
                    ("intensity", 100), ("reflectivity", 100), ("direction", 360)))
    )


def apply(painter, bounds, config, tilt):
    intensity = config["intensity"] / 100
    if not intensity:
        return
    reflectivity = config["reflectivity"] / 100
    profile = config["profile"]
    spectrum = config["spectrum"]
    colors = PALETTES.get(profile, PALETTES[spectrum])
    if profile == "Aurora" and spectrum != "Full":
        colors = PALETTES[spectrum]
    if profile == "Prismatic":
        colors = colors[::2] + colors[1::2]
    angle = radians(config["direction"])
    direction = QPointF(cos(angle), sin(angle))
    extent = abs(direction.x()) * bounds.width() + abs(direction.y()) * bounds.height()
    phase = tilt / 100 * 0.62 * reflectivity
    center = bounds.center() + direction * extent * phase
    width = (0.36 if profile == "Prismatic" else 0.95) * extent
    gradient = QLinearGradient(center - direction * width / 2, center + direction * width / 2)
    gradient.setSpread(QGradient.Spread.ReflectSpread)
    for index, color in enumerate(colors):
        gradient.setColorAt(index / (len(colors) - 1), QColor(color))

    painter.save()
    try:
        # Both passes preserve the source layer's alpha, including text and image cutouts.
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
        painter.setOpacity(intensity)
        painter.fillRect(bounds, gradient)
        if reflectivity:
            highlight_angle = angle + (0.65 if config["pattern"] == "Faceted" else 0)
            highlight_direction = QPointF(cos(highlight_angle), sin(highlight_angle))
            interval = {"Smooth": extent * 0.7, "Brushed": 1.15, "Faceted": 4.5}[config["pattern"]]
            shine = QLinearGradient(center, center + highlight_direction * interval)
            shine.setSpread(QGradient.Spread.RepeatSpread)
            shine.setColorAt(0, QColor(255, 255, 255, 0))
            shine.setColorAt(0.45, QColor(255, 255, 255, 0))
            shine.setColorAt(0.63, QColor(255, 255, 255, 225))
            shine.setColorAt(0.83, QColor(255, 255, 255, 0))
            shine.setColorAt(1, QColor(255, 255, 255, 0))
            painter.setOpacity(intensity * reflectivity)
            painter.fillRect(bounds, shine)
    finally:
        painter.restore()
