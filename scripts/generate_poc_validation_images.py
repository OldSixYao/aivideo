"""Generate deterministic synthetic garment fixtures for POC-001.

The fixtures are intentionally simple catalog illustrations. They make local
upload, preprocessing, hashing, and provider contract tests reproducible; they
are not a substitute for approved real SKU photography.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "docs" / "poc" / "sku-validation-set.json"
SIZE = 2048
WHITE = (255, 255, 255)
INK = (35, 38, 42)


def polygon(draw: ImageDraw.ImageDraw, points: list[tuple[int, int]], fill: tuple[int, int, int]) -> None:
    draw.polygon(points, fill=fill, outline=INK, width=12)


def line(draw: ImageDraw.ImageDraw, points: list[tuple[int, int]], fill: tuple[int, int, int] = INK, width: int = 10) -> None:
    draw.line(points, fill=fill, width=width, joint="curve")


def canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (SIZE, SIZE), WHITE)
    draw = ImageDraw.Draw(image)
    draw.ellipse((455, 1650, 1595, 1800), fill=(235, 235, 235))
    return image, draw


def tshirt(draw: ImageDraw.ImageDraw, color: tuple[int, int, int]) -> None:
    polygon(draw, [(650, 560), (430, 720), (600, 1020), (760, 900), (760, 1630), (1288, 1630), (1288, 900), (1448, 1020), (1618, 720), (1398, 560), (1200, 440), (848, 440)], color)
    draw.ellipse((900, 410, 1148, 610), fill=WHITE, outline=INK, width=12)
    line(draw, [(760, 900), (1288, 900)], width=8)


def shirt(draw: ImageDraw.ImageDraw, color: tuple[int, int, int]) -> None:
    polygon(draw, [(700, 480), (510, 650), (600, 980), (760, 870), (760, 1600), (1288, 1600), (1288, 870), (1448, 980), (1538, 650), (1348, 480), (1190, 400), (858, 400)], color)
    for x in range(820, 1280, 110):
        line(draw, [(x, 500), (x, 1560)], fill=(36, 57, 93), width=18)
    polygon(draw, [(858, 400), (1024, 620), (1190, 400), (1110, 350), (1024, 470), (938, 350)], WHITE)
    line(draw, [(1024, 470), (1024, 1570)], width=8)
    for y in (650, 820, 990, 1160, 1330):
        draw.ellipse((994, y, 1054, y + 60), fill=WHITE, outline=INK, width=5)
    draw.rectangle((770, 760, 925, 950), outline=INK, width=10)


def dress(draw: ImageDraw.ImageDraw, color: tuple[int, int, int]) -> None:
    polygon(draw, [(760, 480), (600, 630), (680, 980), (820, 900), (560, 1630), (1488, 1630), (1228, 900), (1368, 980), (1448, 630), (1288, 480), (1150, 410), (898, 410)], color)
    polygon(draw, [(898, 410), (1024, 610), (1150, 410), (1090, 340), (1024, 470), (958, 340)], WHITE)
    line(draw, [(820, 900), (1228, 900)], fill=(224, 224, 224), width=14)
    for x, y in ((760, 1110), (1100, 1260), (860, 1420), (1240, 1480), (1010, 1160)):
        draw.ellipse((x, y, x + 34, y + 34), fill=(242, 157, 183), outline=(120, 40, 70), width=4)


def jacket(draw: ImageDraw.ImageDraw, color: tuple[int, int, int]) -> None:
    polygon(draw, [(700, 470), (490, 650), (570, 1010), (760, 900), (760, 1600), (1288, 1600), (1288, 900), (1478, 1010), (1558, 650), (1348, 470), (1180, 390), (868, 390)], color)
    polygon(draw, [(868, 390), (950, 610), (1024, 520), (1098, 610), (1180, 390), (1110, 340), (1024, 470), (938, 340)], color)
    line(draw, [(1024, 520), (1024, 1580)], fill=(210, 220, 185), width=8)
    draw.rectangle((790, 880, 960, 1090), outline=INK, width=12)
    draw.rectangle((1088, 880, 1258, 1090), outline=INK, width=12)


def trousers(draw: ImageDraw.ImageDraw, color: tuple[int, int, int]) -> None:
    polygon(draw, [(700, 430), (1348, 430), (1390, 1590), (1110, 1590), (1024, 950), (938, 1590), (658, 1590)], color)
    draw.rectangle((700, 390, 1348, 520), fill=color, outline=INK, width=12)
    line(draw, [(850, 520), (900, 680)], width=8)
    line(draw, [(1198, 520), (1148, 680)], width=8)
    line(draw, [(1024, 520), (1024, 950)], fill=(90, 90, 90), width=7)


def skirt(draw: ImageDraw.ImageDraw, color: tuple[int, int, int]) -> None:
    draw.rectangle((760, 440, 1288, 570), fill=color, outline=INK, width=12)
    polygon(draw, [(780, 540), (1268, 540), (1490, 1630), (558, 1630)], color)
    for x in range(650, 1410, 120):
        line(draw, [(1024 + (x - 1024) // 4, 590), (x, 1600)], fill=(205, 198, 182), width=7)


def hoodie(draw: ImageDraw.ImageDraw, color: tuple[int, int, int]) -> None:
    polygon(draw, [(680, 560), (450, 760), (600, 1070), (760, 930), (760, 1600), (1288, 1600), (1288, 930), (1448, 1070), (1598, 760), (1368, 560), (1180, 450), (868, 450)], color)
    draw.ellipse((830, 300, 1218, 680), fill=color, outline=INK, width=12)
    draw.ellipse((900, 400, 1148, 650), fill=WHITE, outline=INK, width=10)
    line(draw, [(930, 560), (965, 700)], fill=(220, 220, 220), width=8)
    line(draw, [(1118, 560), (1083, 700)], fill=(220, 220, 220), width=8)
    draw.ellipse((850, 790, 910, 850), fill=WHITE, outline=INK, width=5)
    draw.rectangle((925, 805, 985, 835), fill=WHITE, outline=INK, width=5)
    draw.rounded_rectangle((860, 1130, 1188, 1400), radius=45, outline=INK, width=12)
    draw.rectangle((790, 1530, 950, 1620), fill=(30, 30, 30))


def cardigan(draw: ImageDraw.ImageDraw, color: tuple[int, int, int]) -> None:
    polygon(draw, [(700, 500), (500, 690), (610, 1010), (760, 910), (760, 1590), (1288, 1590), (1288, 910), (1438, 1010), (1548, 690), (1348, 500), (1180, 420), (868, 420)], color)
    polygon(draw, [(868, 420), (1024, 700), (1180, 420), (1100, 350), (1024, 520), (948, 350)], WHITE)
    line(draw, [(1024, 700), (1024, 1570)], width=8)
    for y in (790, 950, 1110, 1270, 1430):
        draw.ellipse((994, y, 1054, y + 60), fill=(245, 208, 102), outline=INK, width=5)
    for x in range(780, 1280, 42):
        line(draw, [(x, 760), (x, 1540)], fill=(115, 40, 56), width=3)


def overshirt(draw: ImageDraw.ImageDraw, color: tuple[int, int, int]) -> None:
    polygon(draw, [(700, 480), (500, 650), (600, 1000), (760, 880), (760, 1600), (1288, 1600), (1288, 880), (1448, 1000), (1548, 650), (1348, 480), (1190, 400), (858, 400)], color)
    for x in range(760, 1290, 130):
        line(draw, [(x, 430), (x, 1590)], fill=(238, 226, 194), width=36)
    for y in range(540, 1600, 150):
        line(draw, [(760, y), (1288, y)], fill=(238, 226, 194), width=36)
    polygon(draw, [(858, 400), (1024, 620), (1190, 400), (1110, 350), (1024, 470), (938, 350)], (238, 226, 194))
    line(draw, [(1024, 470), (1024, 1580)], width=8)
    draw.rectangle((780, 900, 950, 1090), outline=INK, width=12)
    draw.rectangle((1098, 900, 1268, 1090), outline=INK, width=12)


def polo(draw: ImageDraw.ImageDraw, upper: tuple[int, int, int], lower: tuple[int, int, int]) -> None:
    polygon(draw, [(660, 520), (430, 740), (590, 1030), (760, 900), (760, 1600), (1288, 1600), (1288, 900), (1458, 1030), (1618, 740), (1388, 520), (1190, 420), (858, 420)], upper)
    draw.rectangle((760, 1070, 1288, 1600), fill=lower)
    polygon(draw, [(858, 420), (1024, 650), (1190, 420), (1110, 350), (1024, 500), (938, 350)], WHITE)
    line(draw, [(1024, 500), (1024, 780)], width=8)
    for y in (585, 665, 745):
        draw.ellipse((994, y, 1054, y + 60), fill=WHITE, outline=INK, width=5)


RENDERERS = {
    "tshirt_solid": lambda draw: tshirt(draw, (126, 184, 218)),
    "shirt_stripe": lambda draw: shirt(draw, (246, 246, 242)),
    "dress_floral": lambda draw: dress(draw, (30, 54, 92)),
    "jacket_utility": lambda draw: jacket(draw, (105, 122, 72)),
    "trousers_wide": lambda draw: trousers(draw, (69, 72, 78)),
    "skirt_pleated": lambda draw: skirt(draw, (239, 231, 211)),
    "hoodie_mark": lambda draw: hoodie(draw, (35, 35, 38)),
    "cardigan_rib": lambda draw: cardigan(draw, (119, 39, 57)),
    "overshirt_check": lambda draw: overshirt(draw, (128, 91, 61)),
    "polo_colorblock": lambda draw: polo(draw, (242, 220, 128), (37, 58, 103)),
}


def generate(manifest_path: Path = MANIFEST) -> list[Path]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    output_paths: list[Path] = []
    for product in manifest["products"]:
        render_style = product.get("render_style")
        if render_style is None:
            continue
        renderer = RENDERERS[render_style]
        image, draw = canvas()
        renderer(draw)
        output = manifest_path.parent / product["image"]
        output.parent.mkdir(parents=True, exist_ok=True)
        image.save(output, format="PNG", optimize=True)
        output_paths.append(output)
    return output_paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    args = parser.parse_args()
    for path in generate(args.manifest):
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
