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
    return [starter("Scientific Reference", "Scientific Archive", science, True),
            fantasy_card(), template("Blank Custom"), fantasy_card(True),
            battler(), sports()]


def designed(name, preset, panels, entries, labels=()):
    fields = [field(label, kind, required=i == 0)
              for i, (label, kind, *rest) in enumerate(entries)]
    front = [
        element("Background", 0, 0, 63.5, 88.9, locked=True, radius=0, thickness=0),
        element("Frame", 1.6, 1.6, 60.3, 85.7, thickness=0.65, radius=2.8),
        element("Frame", 3, 3, 57.5, 82.9, thickness=0.2, radius=1.8),
    ]
    for position in panels:
        front.append(element("Shape", *position, thickness=0.25, radius=1.2))
    for text, position, size in labels:
        front.append(element("Text", *position, text=text, size=size))
    for definition, (_, _, kind, position, size) in zip(fields, entries):
        front.append(element(kind, *position, binding=definition["id"], size=size,
                             italic=definition["name"] == "Flavor text"))
    front.extend([
        element("Divider", 5, 81, 53.5, 1, thickness=0.2),
        element("Text", 5, 82, 29, 3.4, size=1.8, text="{collection}"),
        element("Card code", 35, 82, 23.5, 3.4, size=1.8),
    ])
    back = [
        element("Background", 0, 0, 63.5, 88.9, locked=True, thickness=0),
        element("Frame", 2, 2, 59.5, 84.9, thickness=0.6),
        element("Text", 9, 38, 45, 10, text="{collection}", size=3.8),
        element("Card code", 9, 50, 45, 6, size=2.6),
    ]
    return template(name, preset=preset, fields=fields, front=front, back=back)


def fantasy_card(spell=False):
    panels = [(5, 5, 53.5, 8), (5, 14, 53.5, 33),
              (5, 48, 53.5, 6), (5, 55, 53.5, 19)]
    entries = [
        ("Card title", "text", "Text", (7, 6, 38, 6), 3.5),
        ("Cost", "text", "Text", (48, 6, 8, 6), 2.4),
        ("Main artwork", "image", "Image", (6, 15, 51.5, 31), 2.8),
        ("Type line", "text", "Text", (7, 49, 36, 4), 2.5),
        ("Rarity", "text", "Text", (45, 49, 12, 4), 2.1),
        ("Spell effect" if spell else "Abilities", "multiline", "Text",
         (7, 56, 49, 11), 2.4),
        ("Flavor text", "multiline", "Text", (7, 68, 49, 5), 2),
    ]
    if not spell:
        panels += [(29, 75, 14, 5.5), (44, 75, 14.5, 5.5)]
        entries += [("Power", "number", "Statistic", (30, 76, 12, 4), 1.8),
                    ("Toughness", "number", "Statistic", (45, 76, 12.5, 4), 1.55)]
    return designed("Fantasy Spell" if spell else "Fantasy Collectible",
                    "Ornate Fantasy", panels, entries)


def battler():
    return designed("Creature Battler", "Dark Collector",
        [(5, 5, 53.5, 8), (5, 14, 53.5, 31), (5, 46, 53.5, 6),
         (5, 53, 53.5, 10), (5, 64, 53.5, 10), (5, 75, 53.5, 5.5)],
        [("Creature name", "text", "Text", (7, 6, 34, 6), 3.2),
         ("HP", "number", "Statistic", (42, 6, 15, 6), 2.5),
         ("Artwork", "image", "Image", (6, 15, 51.5, 29), 2.7),
         ("Element", "text", "Text", (7, 47, 25, 4), 2.3),
         ("Stage", "text", "Text", (34, 47, 23, 4), 2.3),
         ("Attack 1", "text", "Text", (7, 54, 28, 3.5), 2.3),
         ("Damage 1", "number", "Statistic", (36, 54, 21, 3.5), 1.8),
         ("Attack 1 effect", "multiline", "Text", (7, 58, 49, 4.5), 1.9),
         ("Attack 2", "text", "Text", (7, 65, 28, 3.5), 2.3),
         ("Damage 2", "number", "Statistic", (36, 65, 21, 3.5), 1.8),
         ("Attack 2 effect", "multiline", "Text", (7, 69, 49, 4.5), 1.9),
         ("Weakness", "text", "Text", (7, 76, 16, 4), 1.8),
         ("Resistance", "text", "Text", (24, 76, 17, 4), 1.8),
         ("Retreat", "text", "Text", (42, 76, 15, 4), 1.8)])


def sports():
    return designed("Sports Collectible", "Minimal Modern",
        [(5, 5, 53.5, 8), (5, 14, 53.5, 39), (5, 54, 53.5, 9),
         (5, 64, 53.5, 16)],
        [("Player name", "text", "Text", (7, 6, 36, 6), 3.3),
         ("Number", "text", "Text", (45, 6, 12, 6), 2.5),
         ("Player photo", "image", "Image", (6, 15, 51.5, 37), 2.7),
         ("Team", "text", "Text", (7, 55, 30, 4), 2.5),
         ("Position", "text", "Text", (39, 55, 18, 4), 2.2),
         ("Season", "text", "Text", (7, 59, 49, 3.5), 2),
         ("Games", "number", "Statistic", (7, 65, 23, 4), 2),
         ("Points", "number", "Statistic", (33, 65, 23, 4), 2),
         ("Assists", "number", "Statistic", (7, 70, 23, 4), 2),
         ("Rebounds", "number", "Statistic", (33, 70, 23, 4), 2),
         ("Highlights", "multiline", "Text", (7, 75, 49, 4), 1.9)])
