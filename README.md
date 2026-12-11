# DeckArchWizard

**v0.2.0**

DeckArchWizard is an offline desktop card design studio. It supports collections with shared dimensions, reusable front and back templates, and independent card content.

Run from the existing Windows virtual environment.

```powershell
.\.venv\Scripts\python.exe -m deckarchwizard
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

For a fresh Python 3.12 environment, install dependencies with `python -m pip install -r requirements.txt`.

## Editor

- The **Cards** tab contains collection, template, and card-style controls. Switch
  to **Elements** for fields, artwork import, and adding layers.

- Select Scientific Reference, Fantasy Collectible, or Blank Custom. Add Card creates another card using the selected card’s template.
- Above the canvas, use the **Front** and **Back** tabs, then **Background Colors…**. The header shows the current card and template, and **Export PNG** is beside the face controls. Set the base color and optionally a gradient end color; leave the gradient blank for a solid background. This edits the current card unless **Edit shared template** is on.
- Edit Fields defines reusable slots. Edit Card Values changes the selected card. Import Image embeds artwork into the selected unlocked Image or Icon layer; if no such layer is selected, it creates a new image layer. Bound images update the card's field value, or the field default in shared-template mode. Choose existing embedded artwork in element properties.
- Use the canvas to move a layer or drag its lower-right handle to resize it. Double-click a layer to edit its properties. Middle-drag to pan and use Fit to recenter the canvas. Positions and dimensions use millimeters. The six alignment buttons align the selected unlocked layer to the card edges or center. Table content uses one row per line and a pipe between cells. Repeating panels use one entry per line. Stat bars use a range of 0–100.
- Save Layout as Template creates a reusable project template. Edit shared template exposes the base layers, so cards continue to inherit edits except where they specify overrides. Field names can change while their IDs and card values stay stable.
- Collection & Format controls shared physical size, bleed, safe zone, DPI, and collector code pattern. The pattern supports `{prefix}`, `{series}`, `{number:03d}`, `{revision}`, and `{variant}`. Card Details also supports explicit collector codes and separate external identifiers.
- The default trimmed PNG is 750 × 1050 pixels at 300 DPI. Export supports either surface and optional bleed. Changing collection dimensions changes the trim area and keeps existing layers at their physical positions. Preview hides edit guides and unfilled field labels.

## Settings

Use **Settings…** in the top toolbar (Ctrl+,) to select Studio Gold, Midnight
Blue, or Paper, and set the starting grid and snap options. These settings are
saved for the Windows user, not in the portable app folder or the project.
Themes affect the editor only: they don't recolor cards, PNGs, or print output.
The controls above the canvas still change grid and snap for the current session.

## Project files

The `.deckarch` extension identifies DeckArchWizard project files. A project is UTF-8 JSON with a format version and embedded PNG assets. The project file can be moved with its images intact. Saving uses a temporary sibling followed by atomic replacement. The loader does not execute serialized data or resolve asset paths.

The model separates physical format, collection, template, card content, and styles. The interactive canvas and exports use the same painter. Foil settings are stored with the layer and can be inherited from templates or overridden by individual cards.

## Foil and printing

- Select an unlocked layer and open **Foil Settings**. Choose Holographic, Prismatic, Aurora, Metallic Gold, or Metallic Silver. Adjust intensity, reflectivity, direction, spectrum, and pattern. Spectrum applies to the rainbow profiles. Foil respects the layer's shapes, text, and image transparency.
- Use **Foil tilt** or **Animate** on the canvas. PNG and PDF exports use the slider's position.
- **Export PNG** offers Digital card, Base artwork, and Foil mask. Match the surface and bleed for each export. The grayscale mask uses white for foil, black for uncovered areas, and gray for partial coverage. Confirm physical foil file requirements with the printer.
- **Print…** opens your computer’s print dialog after you choose the card sheet settings. Pick a printer and confirm there. **Save PDF…** creates an actual-size PDF instead, without requiring a printer. Both paths can lay out the current card or collection on US Letter or A4. Choose front, back, or matched duplex pages, with optional bleed and crop marks. Set the PDF viewer to **Actual size (100%)** and use the matching duplex flip edge if printing back-to-back. Simulated foil prints as color with ordinary ink or toner.

## Portable Windows release

On Windows x64, install the build dependencies and generate the portable release.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -B packaging/build_windows.py
```

The build verifies the bundled executable and creates `dist/DeckArchWizard-Windows-x64.zip`. Extract the ZIP or copy the entire `dist/DeckArchWizard` folder to a USB drive. Launch `DeckArchWizard.exe` with its `_internal` folder alongside it. The bundle includes a quick-start guide and third-party notices and sources.

## Windows candidate checks

The Windows assurance job runs the regression suite, checks color controls at
multiple Qt display scales, builds the ZIP, and smoke-tests the executable
after extraction. It reports a hash but does not publish a ZIP or create a release.
For a manual check before distribution, open the extracted Windows build,
change each side’s background, then save, reopen, and export a sample card.
