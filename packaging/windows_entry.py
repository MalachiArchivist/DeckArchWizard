"""Entry point for the portable Windows build."""
import sys
from pathlib import Path

from deckarchwizard.editor import main


def smoke_test(folder):
    from PIL import Image
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    from deckarchwizard import model
    from deckarchwizard.appearance import Preferences
    from deckarchwizard.editor import Editor
    from deckarchwizard.printing import print_pdf
    from deckarchwizard.render import export_png, import_image

    app = QApplication([])
    preferences_path = str(folder / "Preferences.ini")
    preferences = Preferences("paper", True, True)
    if not preferences.write(QSettings(preferences_path, QSettings.Format.IniFormat)):
        raise RuntimeError("Could not save temporary app settings.")
    editor = Editor(QSettings(preferences_path, QSettings.Format.IniFormat))
    if editor.windowIcon().isNull():
        raise RuntimeError("Portable build is missing the application icon.")
    if editor.preferences != preferences or not editor.grid or not editor.snap:
        raise RuntimeError("Portable build did not restore the selected workspace settings.")
    editor.show()
    app.processEvents()

    source = folder / "image.png"
    Image.new("RGB", (10, 10), "#39a896").save(source)
    key = model.uid()
    editor.data["assets"][key] = import_image(source)
    field_id = editor.definition["fields"][0]["id"]
    image_id = editor.definition["fields"][2]["id"]
    editor.card["values"].update({field_id: "Portable build", image_id: key})
    editor.definition["back"][1]["foil"] = {"profile": "Metallic Gold", "pattern": "Brushed"}
    model.add_card(editor.data, editor.definition["id"])

    project = folder / "Smoke.deckarch"
    if not editor.write_project(project):
        raise RuntimeError("Could not save smoke-test project.")
    source.unlink()
    data = model.load(project)
    if len(data["cards"]) != 2 or len(data["assets"]) != 1:
        raise RuntimeError("Portable project lost card records or its embedded image.")
    card, definition = data["cards"][0], data["templates"][0]
    for side in model.SURFACES:
        destination = folder / f"{side}.png"
        export_png(destination, data, card, definition, side)
        with Image.open(destination) as image:
            if image.size != (750, 1050):
                raise RuntimeError(f"Unexpected {side} export size.")
            if side == "front" and image.getpixel((375, 380))[:3] != (57, 168, 150):
                raise RuntimeError("Front export lost the imported image.")
    mask = folder / "foil-mask.png"
    export_png(mask, data, card, definition, "back", finish="mask")
    with Image.open(mask) as image:
        if image.mode != "L" or image.getextrema() != (0, 255):
            raise RuntimeError("Foil mask is empty or has an unexpected format.")
    pdf = folder / "print.pdf"
    print_pdf(pdf, data, data["cards"], paper="US Letter", sides="long",
              finish="digital", bleed=True, marks=True)
    if not pdf.read_bytes().startswith(b"%PDF-"):
        raise RuntimeError("Print-ready PDF was not created.")
    # Verify the packaged print module and shared print renderer without
    # prompting on CI or submitting anything to a physical printer.
    from PySide6.QtGui import QPageSize
    from PySide6.QtPrintSupport import QPrinter
    from deckarchwizard.printing import draw_sheets

    virtual_print = folder / "print-device.pdf"
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(virtual_print))
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    printer.setResolution(data["format"]["dpi"])
    printer.setFullPage(True)
    draw_sheets(printer, data, [card], sides="front", finish="digital",
                bleed=True, marks=True, tilt=0)
    if not virtual_print.read_bytes().startswith(b"%PDF-"):
        raise RuntimeError("Packaged Qt print engine did not render the card sheet.")
    editor.close()
    (folder / "passed.txt").write_text("DeckArchWizard portable smoke test passed.\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        import traceback

        folder = Path(sys.argv[2])
        try:
            smoke_test(folder)
        except Exception:
            (folder / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
            raise SystemExit(1)
    else:
        raise SystemExit(main())
