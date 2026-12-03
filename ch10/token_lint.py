"""Design-token linter for ledger-web CSS. Stdlib only.

Checks every declaration against design/tokens.json:
  raw-colour     a colour literal instead of var(--color-*)        (suggests the nearest token)
  unknown-token  var(--x) that the tokens file does not define
  off-scale      margin/padding/gap, font-size or border-radius not on the token scale
  font           a font-family other than the token
  contrast       text colour on its background below WCAG 2.x AA (4.5:1; 3:1 for text >= 24px)
Usage: python3 token_lint.py [--tokens design/tokens.json] design/flows/*.css"""
import json, re, sys
from pathlib import Path

ARGS = sys.argv[1:]
TOKFILE = ARGS.pop(ARGS.index("--tokens") + 1) if "--tokens" in ARGS else str(Path(__file__).parent / "design/tokens.json")
ARGS = [a for a in ARGS if a != "--tokens"]
TOK = json.loads(Path(TOKFILE).read_text())
COLORS = {f"--color-{k}": v.upper() for k, v in TOK["color"].items()}
VARS = dict(COLORS, **{"--font-family": TOK["font-family"]})
SCALES = {"space": TOK["space"], "font-size": TOK["font-size"], "radius": TOK["radius"]}
SPACE_PROPS = ("margin", "margin-top", "margin-bottom", "margin-left", "margin-right", "padding", "gap")

def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def luminance(h):
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b

def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)

def nearest(h):
    return min(COLORS, key=lambda k: sum((x - y) ** 2 for x, y in zip(rgb(COLORS[k]), rgb(h))))

def resolve(v):
    m = re.fullmatch(r"var\((--[\w-]+)\)", v.strip())
    return VARS.get(m[1]) if m else v.strip()

def rules(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
        decls = [tuple(x.strip() for x in d.split(":", 1)) for d in body.split(";") if ":" in d]
        yield sel.strip(), decls

def lint(path):
    out, body_bg = [], "#FFFFFF"
    for sel, decls in rules(Path(path).read_text()):
        d = dict(decls)
        if sel == "body" and "background" in d and resolve(d["background"]):
            body_bg = resolve(d["background"])
        for prop, val in decls:
            for var in re.findall(r"var\((--[\w-]+)\)", val):
                if var not in VARS:
                    out.append(("unknown-token", sel, f"{prop}: {val} is not in tokens.json"))
            for lit in re.findall(r"#[0-9A-Fa-f]{6}\b", val):
                out.append(("raw-colour", sel, f"{prop}: {lit} -> var({nearest(lit)})"))
            if prop in SPACE_PROPS or prop in ("font-size", "border-radius"):
                scale = SCALES["font-size" if prop == "font-size" else "radius" if prop == "border-radius" else "space"]
                for px in re.findall(r"(\d+)px", val):
                    if int(px) not in scale:
                        out.append(("off-scale", sel, f"{prop}: {px}px (scale {scale})"))
            if prop == "font-family" and resolve(val) != TOK["font-family"]:
                out.append(("font", sel, f"font-family: {val}"))
        fg = resolve(d.get("color", "")) if "color" in d else None
        bg = resolve(d.get("background", "")) if "background" in d else body_bg
        if fg and fg.startswith("#") and bg and bg.startswith("#"):
            size = int(re.search(r"(\d+)px", d.get("font-size", "16px"))[1])
            need = 3.0 if size >= 24 else 4.5
            ratio = contrast(fg, bg)
            if ratio < need:
                out.append(("contrast", sel, f"{fg} on {bg} = {ratio:.2f}:1, needs {need}:1"))
    return out

def main(paths):
    print(f"tokens: {TOK['_source']}")
    kinds = ["raw-colour", "unknown-token", "off-scale", "font", "contrast"]
    print(f"{'flow':<14}" + "".join(f"{k:>14}" for k in kinds) + f"{'total':>8}")
    details = []
    for p in paths:
        f = lint(p)
        details.append((p, f))
        print(f"{Path(p).stem:<14}" + "".join(f"{sum(x[0] == k for x in f):>14}" for k in kinds) + f"{len(f):>8}")
    for p, f in details:
        shown = [x for x in f if x[0] in ("contrast", "unknown-token")]
        if shown:
            print(f"\n{Path(p).name}:")
            for kind, sel, msg in shown:
                print(f"  {kind:<14}{sel:<16}{msg}")
    return 1 if any(f for _, f in details) else 0

if __name__ == "__main__":
    sys.exit(main(ARGS))
