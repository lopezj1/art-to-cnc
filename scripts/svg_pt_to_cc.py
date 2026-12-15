"""Make a VectorCraft SVG export import at true size in Carbide Create.

VectorCraft exports unitless SVG coordinates in points (72 per inch).
Carbide Create reads unitless SVG at 96 per inch, so everything comes in
at 72/96 = 75 % size (a 2.75" nub becomes 2.06").

This rescales every coordinate by 96/72 and writes width/height in inches,
so the file is right whether the importer uses the units or assumes 96 DPI.

Usage: python svg_pt_to_cc.py in.svg [out.svg]   (default: overwrite in.svg)
"""

import re
import sys

K = 96.0 / 72.0
NUM = r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def fmt(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def scale_nums(text):
    return re.sub(NUM, lambda m: fmt(float(m.group(0)) * K), text)


def scale_d(d):
    # Scale every number except the rotation and the two flags of arc commands.
    out, cmd, idx = [], None, 0
    for tok in re.findall(r"[A-Za-z]|" + NUM, d):
        if tok.isalpha():
            cmd, idx = tok, 0
            out.append(tok)
            continue
        if cmd in ("A", "a") and idx % 7 in (2, 3, 4):
            out.append(tok)
        else:
            out.append(fmt(float(tok) * K))
        idx += 1
    return " ".join(out)


GEOM_ATTRS = (
    "x",
    "y",
    "x1",
    "y1",
    "x2",
    "y2",
    "cx",
    "cy",
    "r",
    "rx",
    "ry",
    "width",
    "height",
    "stroke-width",
    "points",
)


def convert(svg):
    if 'data-cc-scaled="96"' in svg:
        return svg  # already converted
    m = re.search(r"<svg\b[^>]*>", svg)
    root = m.group(0)
    vb = re.search(r'viewBox="([^"]*)"', root)
    if vb:
        x, y, w, h = (float(v) for v in re.split(r"[\s,]+", vb.group(1).strip()))
    else:
        x = y = 0.0
        w = float(re.search(r'\swidth="(' + NUM + ")", root).group(1))
        h = float(re.search(r'\sheight="(' + NUM + ")", root).group(1))
    new_root = re.sub(r'\s(width|height|viewBox)="[^"]*"', "", root)
    new_root = new_root[:-1].rstrip("/").rstrip() + (
        f' width="{fmt(w / 72)}in" height="{fmt(h / 72)}in"'
        f' viewBox="{fmt(x * K)} {fmt(y * K)} {fmt(w * K)} {fmt(h * K)}"'
        ' data-cc-scaled="96">'
    )
    body = svg[m.end() :]
    if re.search(r"\btransform=", body):
        sys.exit("transform= found: flatten transforms in VectorCraft before export")
    body = re.sub(r'\sd="([^"]*)"', lambda mm: f' d="{scale_d(mm.group(1))}"', body)
    for a in GEOM_ATTRS:
        body = re.sub(
            r"(\s" + a + r'=")([^"]*)"',
            lambda mm: mm.group(1) + scale_nums(mm.group(2)) + '"',
            body,
        )
    body = re.sub(
        r"(stroke-width:\s*)(" + NUM + ")",
        lambda mm: mm.group(1) + fmt(float(mm.group(2)) * K),
        body,
    )
    return svg[: m.start()] + new_root + body


if __name__ == "__main__":
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else src
    with open(src, encoding="utf-8") as f:
        text = f.read()
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(convert(text))
    print(f"wrote {dst} (x{K:.4f}, 96 units = 1 in)")
