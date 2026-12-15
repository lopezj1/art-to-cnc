"""Cut drag-engrave time: join touching line fragments, drop specks, reorder.

Every separate path costs Carbide Create one retract + plunge, which on a
drag engraver takes longer than the engraving itself. Bitmap traces split
lines at every junction, so a piece can end up with ~3x the lifts it needs.

Only black engraving paths change. Red (cut) and blue (reference box) paths
and all other elements are copied as they are.

Usage:
  python svg_engrave_optimize.py in.svg out.svg [--join 0.005] [--min 0.02] [--upi 96]
    --join  join path ends closer than this many inches (default 0.005")
    --min   drop engraving paths shorter than this many inches (default 0.02")
    --upi   SVG units per inch (96 after svg_pt_to_cc.py; 72 for a raw VectorCraft export)
"""

import argparse
import math
import re

NUM = r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
KEEP_COLORS = ("#ff0000", "red", "#0000ff", "blue")


def parse_subpaths(d):
    """-> list of (segments, closed). Segment: ('L', p0, p1) or ('C', p0, c1, c2, p1)."""
    toks = re.findall(r"[A-Za-z]|" + NUM, d)
    i, cmd, cur, start = 0, None, (0.0, 0.0), (0.0, 0.0)
    out, segs, closed = [], [], False
    last_c2 = None

    def num():
        nonlocal i
        v = float(toks[i])
        i += 1
        return v

    def flush():
        nonlocal segs, closed
        if segs:
            out.append((segs, closed))
        segs, closed = [], False

    while i < len(toks):
        if toks[i].isalpha():
            cmd = toks[i]
            i += 1
            if cmd in "Zz":
                if math.dist(cur, start) > 1e-9:
                    segs.append(("L", cur, start))
                closed = True
                cur = start
                flush()
                continue
        rel = cmd.islower()
        c = cmd.upper()
        ox, oy = cur if rel else (0.0, 0.0)
        if c == "M":
            flush()
            cur = start = (num() + ox, num() + oy)
            cmd = "l" if rel else "L"
        elif c == "L":
            p = (num() + ox, num() + oy)
            segs.append(("L", cur, p))
            cur = p
        elif c == "H":
            p = (num() + ox, cur[1])
            segs.append(("L", cur, p))
            cur = p
        elif c == "V":
            p = (cur[0], num() + oy)
            segs.append(("L", cur, p))
            cur = p
        elif c == "C":
            c1 = (num() + ox, num() + oy)
            c2 = (num() + ox, num() + oy)
            p = (num() + ox, num() + oy)
            segs.append(("C", cur, c1, c2, p))
            last_c2, cur = c2, p
            continue
        elif c == "S":
            c1 = (2 * cur[0] - last_c2[0], 2 * cur[1] - last_c2[1]) if last_c2 else cur
            c2 = (num() + ox, num() + oy)
            p = (num() + ox, num() + oy)
            segs.append(("C", cur, c1, c2, p))
            last_c2, cur = c2, p
            continue
        elif c == "Q":
            q = (num() + ox, num() + oy)
            p = (num() + ox, num() + oy)
            c1 = (cur[0] + 2 / 3 * (q[0] - cur[0]), cur[1] + 2 / 3 * (q[1] - cur[1]))
            c2 = (p[0] + 2 / 3 * (q[0] - p[0]), p[1] + 2 / 3 * (q[1] - p[1]))
            segs.append(("C", cur, c1, c2, p))
            cur = p
        else:
            raise SystemExit(
                f"unsupported path command {cmd!r} (arcs): flatten in VectorCraft first"
            )
        last_c2 = None
    flush()
    return out


def seg_len(s):
    if s[0] == "L":
        return math.dist(s[1], s[2])
    a, b, c, d = s[1:]
    pts = [
        tuple(
            (1 - u) ** 3 * a[k]
            + 3 * (1 - u) ** 2 * u * b[k]
            + 3 * (1 - u) * u * u * c[k]
            + u**3 * d[k]
            for k in (0, 1)
        )
        for u in [j / 12 for j in range(13)]
    ]
    return sum(math.dist(pts[j], pts[j + 1]) for j in range(12))


def rev(segs):
    return [
        ("L", s[2], s[1]) if s[0] == "L" else ("C", s[4], s[3], s[2], s[1]) for s in reversed(segs)
    ]


def fmt(v):
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def to_d(segs, closed):
    p = segs[0][1]
    parts = [f"M{fmt(p[0])} {fmt(p[1])}"]
    for s in segs:
        pts = s[2:] if s[0] == "L" else s[2:]
        parts.append(s[0] + " ".join(f"{fmt(q[0])} {fmt(q[1])}" for q in pts))
    if closed:
        parts.append("Z")
    return " ".join(parts)


class Grid:
    def __init__(self, cell):
        self.cell, self.g = cell, {}

    def key(self, p):
        return (int(p[0] // self.cell), int(p[1] // self.cell))

    def add(self, p, item):
        self.g.setdefault(self.key(p), []).append((p, item))

    def near(self, p):
        kx, ky = self.key(p)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                yield from self.g.get((kx + dx, ky + dy), ())


def join(open_paths, tol):
    """Greedy chaining of open paths whose ends are within tol."""
    alive = [True] * len(open_paths)
    grid = Grid(max(tol, 1e-6))
    for i, s in enumerate(open_paths):
        grid.add(s[0][1], (i, 0))
        grid.add(s[-1][-1], (i, 1))

    def take_near(p, me):
        best = None
        for q, (j, end) in grid.near(p):
            if j == me or not alive[j]:
                continue
            dd = math.dist(p, q)
            if dd <= tol and (best is None or dd < best[0]):
                best = (dd, j, end)
        return best

    chains = []
    for i in range(len(open_paths)):
        if not alive[i]:
            continue
        alive[i] = False
        chain = list(open_paths[i])
        for side in ("tail", "head"):
            while True:
                p = chain[-1][-1] if side == "tail" else chain[0][1]
                hit = take_near(p, i)
                if not hit:
                    break
                _, j, end = hit
                alive[j] = False
                other = open_paths[j]
                if side == "tail":
                    if end == 1:
                        other = rev(other)
                    if math.dist(p, other[0][1]) > 1e-9:
                        chain.append(("L", p, other[0][1]))
                    chain.extend(other)
                else:
                    if end == 0:
                        other = rev(other)
                    if math.dist(other[-1][-1], p) > 1e-9:
                        other = other + [("L", other[-1][-1], p)]
                    chain = other + chain
        closed = len(chain) > 1 and math.dist(chain[0][1], chain[-1][-1]) <= tol
        if closed and math.dist(chain[0][1], chain[-1][-1]) > 1e-9:
            chain.append(("L", chain[-1][-1], chain[0][1]))
        chains.append((chain, closed))
    return chains


def order(paths):
    """Nearest-neighbour order from the origin; open paths may be reversed."""
    left, out, cur, travel = list(paths), [], (0.0, 0.0), 0.0
    while left:
        best = None
        for k, (segs, closed) in enumerate(left):
            for r, p in ((False, segs[0][1]), (True, segs[-1][-1])):
                if r and closed:
                    continue
                dd = math.dist(cur, p)
                if best is None or dd < best[0]:
                    best = (dd, k, r)
        dd, k, r = best
        segs, closed = left.pop(k)
        if r:
            segs = rev(segs)
        travel += dd
        out.append((segs, closed))
        cur = segs[-1][-1]
    return out, travel


def is_engrave(tag):
    m = re.search(r'stroke="([^"]*)"', tag)
    col = m.group(1).lower() if m else ""
    return col not in KEEP_COLORS and col != "none"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--join", type=float, default=0.005)
    ap.add_argument("--min", type=float, default=0.02)
    ap.add_argument("--upi", type=float, default=96.0)
    a = ap.parse_args()
    with open(a.src, encoding="utf-8") as f:
        svg = f.read()
    if re.search(r"\btransform=", svg):
        raise SystemExit("transform= found: flatten transforms before running this")

    subs = []

    def attr(tag, name):
        m = re.search(r"\s" + name + r'="([^"]*)"', tag)
        return m.group(1) if m else None

    def grab(m):
        tag = m.group(0)
        if not is_engrave(tag):
            return tag
        kind = re.match(r"<(\w+)", tag).group(1)
        if kind == "path":
            d = attr(tag, "d")
        elif kind == "line":
            d = "M{} {} L{} {}".format(*(attr(tag, k) or "0" for k in ("x1", "y1", "x2", "y2")))
        else:  # polyline / polygon
            pts = re.findall(NUM, attr(tag, "points") or "")
            d = (
                "M"
                + " ".join(pts[:2])
                + " L"
                + " ".join(pts[2:])
                + (" Z" if kind == "polygon" else "")
            )
        subs.extend(parse_subpaths(d))
        return ""

    body = re.sub(
        r"<(path|line|polyline|polygon)\b[^>]*?/>|<(path|line|polyline|polygon)\b[^>]*?>\s*</\2>",
        grab,
        svg,
    )

    before = len(subs)
    before_len = sum(seg_len(s) for segs, _ in subs for s in segs) / a.upi
    closed = [(s, True) for s, c in subs if c]
    chains = join([s for s, c in subs if not c], a.join * a.upi) + closed
    kept = [c for c in chains if sum(seg_len(s) for s in c[0]) / a.upi >= a.min]
    dropped = len(chains) - len(kept)
    ordered, travel = order(kept)
    after_len = sum(seg_len(s) for segs, _ in ordered for s in segs) / a.upi

    group = ['<g id="engrave" fill="none" stroke="#000000" stroke-width="1">']
    group += [f'  <path d="{to_d(segs, c)}"/>' for segs, c in ordered]
    group.append("</g>")
    body = body.replace("</svg>", "\n".join(group) + "\n</svg>")
    body = re.sub(r"\n\s*\n+", "\n", body)
    with open(a.dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)
    print(
        f"engrave paths {before} -> {len(ordered)}"
        f' (joined to {len(chains)}, dropped {dropped} under {a.min}")'
    )
    print(
        f'engrave length {before_len:.1f}" -> {after_len:.1f}";'
        f' travel between paths {travel / a.upi:.0f}"'
    )


if __name__ == "__main__":
    main()
