"""Original starter layouts in millimeters."""
from .model import element, field, template


def starter(name, preset, entries, scientific=False):
    fields = [field(label, kind, required=index == 0)
              for index, (label, kind, *_) in enumerate(entries)]
    front = [
        element("Background", 0, 0, 63.5, 88.9, locked=True, radius=0, thickness=0),
        element("Frame", 2, 2, 59.5, 84.9, locked=True, thickness=0.65, radius=3),
        element("Frame", 3.4, 3.4, 56.7, 82.1, locked=True, thickness=0.2, radius=2),
        element("Shape", 5, 5, 53.5, 11, thickness=0.2),
        element("Shape", 5, 20, 53.5, 26, thickness=0.3),
        element("Shape", 5, 48, 53.5, 32, thickness=0.25),
        element("Divider", 5, 81, 53.5, 1),
        element("Card code", 36, 82, 22, 3.5, size=2),
        element("Text", 5, 82, 30, 3.5, size=2, text="{collection}"),
    ]
    for definition, (_, _, kind, position, size) in zip(fields, entries):
        front.append(element(kind, *position, binding=definition["id"], size=size,
                             italic=scientific and definition is fields[0]))
    back = [
        element("Background", 0, 0, 63.5, 88.9, locked=True, radius=0, thickness=0),
        element("Frame", 3, 3, 57.5, 82.9, locked=True, thickness=0.6, radius=3),
        element("Text", 8, 39, 47.5, 9, size=4.2, text="{collection}"),
        element("Card code", 8, 49, 47.5, 6, size=2.8),
    ]
    return template(name, preset=preset, fields=fields, front=front, back=back)


def starters():
    science = [
        ("Scientific name", "text", "Text", (7, 6, 50, 6), 4.6),
        ("Common name", "text", "Text", (7, 12, 50, 4), 2.7),
        ("Reference image", "image", "Image", (5, 20, 53.5, 26), 3),
        ("Classification", "key-value", "Key-value", (7, 49, 48, 4), 2.6),
        ("Characteristics", "multiline", "Text", (7, 53, 48, 4.5), 2.5),
        ("Measured statistic", "number", "Statistic", (7, 58, 48, 4), 2.5),
        ("Description", "multiline", "Description", (7, 62, 48, 6), 2.5),
        ("Environmental significance", "multiline", "Text", (7, 68, 48, 4), 2.4),
        ("Laboratory reference", "text", "Text", (7, 72, 48, 4), 2.4),
        ("Sources", "multiline", "Text", (7, 76, 48, 4), 2.3),
    ]
    fantasy = [
        ("Card title", "text", "Text", (7, 6, 39, 7), 4.6),
        ("Cost or category", "text", "Text", (47, 7, 10, 6), 3),
        ("Main artwork", "image", "Image", (5, 20, 53.5, 26), 3),
        ("Type line", "text", "Text", (7, 49, 35, 5), 3),
        ("Rarity", "text", "Text", (44, 49, 12, 5), 2.5),
        ("Abilities", "multiline", "Description", (7, 55, 48, 11), 2.9),
        ("Flavor text", "multiline", "Text", (7, 66, 48, 7), 2.6),
        ("Statistic", "number", "Statistic", (7, 74, 48, 5), 2.7),
    ]
    return [starter("Scientific Reference", "Scientific Archive", science, True),
            starter("Fantasy Collectible", "Ornate Fantasy", fantasy), template("Blank Custom")]
