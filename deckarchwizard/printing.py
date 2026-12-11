"""Lay out cards at physical size on printable sheets."""
from math import floor
from pathlib import Path
from tempfile import NamedTemporaryFile

from PySide6.QtCore import QMarginsF, QPointF, Qt
from PySide6.QtGui import QColor, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import QDialog

from .render import MM_PER_INCH, card_rect, draw

PAPER_SIZES = {"US Letter": QPageSize.PageSizeId.Letter, "A4": QPageSize.PageSizeId.A4}
MARGIN = 8
GUTTER = 2
MARK_GAP = 0.7
MARK_LENGTH = 2.5


def sheet_slots(page_width, page_height, card_width, card_height, bleed=0, marks=True, margin=MARGIN):
    """Return the trim origin of each card, in millimeters."""
    outside = bleed + (MARK_GAP + MARK_LENGTH if marks else 0)
    cell_width = card_width + 2 * outside
    cell_height = card_height + 2 * outside
    columns = floor((page_width - 2 * margin + GUTTER) / (cell_width + GUTTER))
    rows = floor((page_height - 2 * margin + GUTTER) / (cell_height + GUTTER))
    if columns < 1 or rows < 1:
        raise ValueError("The card with its bleed and crop marks does not fit the selected paper.")
    spread_width = columns * cell_width + (columns - 1) * GUTTER
    spread_height = rows * cell_height + (rows - 1) * GUTTER
    x = (page_width - spread_width) / 2 + outside
    y = (page_height - spread_height) / 2 + outside
    return [(x + column * (cell_width + GUTTER), y + row * (cell_height + GUTTER))
            for row in range(rows) for column in range(columns)]


def back_slot(x, y, page_width, page_height, width, height, sides):
    if (sides == "long") == (page_height >= page_width):
        return page_width - x - width, y
    return x, page_height - y - height


def crop_marks(painter, width, height, bleed):
    painter.setPen(QPen(QColor("#171717"), 0.18, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
    gap = bleed + MARK_GAP
    outer = gap + MARK_LENGTH
    for y in (0, height):
        painter.drawLine(QPointF(-outer, y), QPointF(-gap, y))
        painter.drawLine(QPointF(width + gap, y), QPointF(width + outer, y))
    for x in (0, width):
        painter.drawLine(QPointF(x, -outer), QPointF(x, -gap))
        painter.drawLine(QPointF(x, height + gap), QPointF(x, height + outer))


def validate_sheet(cards, paper, sides, finish):
    if paper not in PAPER_SIZES or sides not in ("front", "back", "long", "short"):
        raise ValueError("Choose a supported paper size and print layout.")
    if finish not in ("digital", "base") or not cards:
        raise ValueError("Choose the artwork and at least one card.")


def draw_sheets(device, data, cards, *, sides, finish, bleed, marks, tilt, margin=MARGIN):
    """Draw identical physical-size artwork on a full-page PDF or print device."""
    sheet = device.pageLayout().fullRect(QPageLayout.Unit.Millimeter)
    page_width, page_height = sheet.width(), sheet.height()
    bounds = card_rect(data)
    width, height = bounds.width(), bounds.height()
    bleed_mm = data["format"]["bleed"] * MM_PER_INCH if bleed else 0
    slots = sheet_slots(page_width, page_height, width, height, bleed_mm, marks, margin)
    templates = {item["id"]: item for item in data["templates"]}
    painter = QPainter()
    if not painter.begin(device):
        raise OSError("Could not start writing the print pages.")
    try:
        first = True
        for start in range(0, len(cards), len(slots)):
            cards_on_sheet = cards[start:start + len(slots)]
            surfaces = ("front", "back") if sides in ("long", "short") else (sides,)
            for surface in surfaces:
                if not first and not device.newPage():
                    raise OSError("Could not add another print page.")
                first = False
                for (x, y), card in zip(slots, cards_on_sheet):
                    if surface == "back" and sides in ("long", "short"):
                        x, y = back_slot(x, y, page_width, page_height, width, height, sides)
                    painter.save()
                    try:
                        scale = device.resolution() / MM_PER_INCH
                        painter.scale(scale, scale)
                        painter.translate(x, y)
                        painter.save()
                        try:
                            draw(painter, data, card, templates[card["template"]], surface,
                                 bleed=bleed_mm, finish=finish, tilt=tilt)
                        finally:
                            painter.restore()
                        if marks:
                            crop_marks(painter, width, height, bleed_mm)
                    finally:
                        painter.restore()
    except Exception:
        if isinstance(device, QPrinter):
            device.abort()
        raise
    finally:
        finished = painter.end()
    if not finished:
        raise OSError("Could not finish writing the print pages.")


def print_with_dialog(parent, data, cards, *, paper, sides, finish, bleed, marks, tilt=0):
    """Use the system dialog; only paint after it has accepted a printer."""
    validate_sheet(cards, paper, sides, finish)
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    duplex = {"long": QPrinter.DuplexMode.DuplexLongSide,
              "short": QPrinter.DuplexMode.DuplexShortSide}
    expected_duplex = duplex.get(sides, QPrinter.DuplexMode.DuplexNone)
    if printer.isValid():
        printer.setPageSize(QPageSize(PAPER_SIZES[paper]))
        printer.setResolution(data["format"]["dpi"])
        printer.setDuplex(expected_duplex)
    dialog = QPrintDialog(printer, parent)
    dialog.setOptions(QPrintDialog.PrintDialogOption.PrintCollateCopies)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return False
    if not printer.isValid():
        raise OSError("The selected printer is unavailable.")
    if dialog.printRange() != QPrintDialog.PrintRange.AllPages:
        raise ValueError("Choose All pages to keep printed card faces paired.")
    if printer.duplex() != expected_duplex:
        raise ValueError("Match the printer's double-sided settings to the card sheet settings, "
                         "or use Save PDF for manual duplex printing.")
    if sides in duplex and printer.pageOrder() == QPrinter.PageOrder.LastPageFirst:
        raise ValueError("Turn off reverse page order to keep printed card faces paired.")
    printer.setDocName(data["collection"]["name"])
    # Use the physical page origin. An equal safe margin on all sides keeps
    # both halves of a duplex sheet aligned even with asymmetric printer margins.
    layout = printer.pageLayout()
    layout.setUnits(QPageLayout.Unit.Millimeter)
    hardware = layout.minimumMargins()
    margin = max(MARGIN, hardware.left(), hardware.top(), hardware.right(), hardware.bottom())
    printer.setFullPage(True)
    draw_sheets(printer, data, cards, sides=sides, finish=finish, bleed=bleed, marks=marks,
                tilt=tilt, margin=margin)
    return True


def print_pdf(path, data, cards, *, paper, sides, finish, bleed, marks, tilt=0):
    validate_sheet(cards, paper, sides, finish)
    path = Path(path)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        writer = QPdfWriter(str(temporary))
        try:
            writer.setPageSize(QPageSize(PAPER_SIZES[paper]))
            writer.setPageMargins(QMarginsF(), QPageLayout.Unit.Millimeter)
            writer.setResolution(data["format"]["dpi"])
            writer.setCreator("DeckArchWizard")
            writer.setTitle(data["collection"]["name"])
            draw_sheets(writer, data, cards, sides=sides, finish=finish, bleed=bleed,
                        marks=marks, tilt=tilt)
        finally:
            del writer
        if temporary.stat().st_size == 0:
            raise OSError("The exported PDF is empty.")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
