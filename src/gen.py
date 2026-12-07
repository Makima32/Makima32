"""Genera los SVG animados del README de perfil (estética OTY-VISION).

Uso:  python src/gen.py      (desde la raíz del repo)
Necesita fontTools y las fuentes en src/fonts/ (ver README de src).
Cada SVG lleva incrustado un subconjunto WOFF de las fuentes que usa,
así GitHub lo pinta igual sin cargar nada de fuera.
"""
import base64, html, io, math, re
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools import subset

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
FONT_DIR = Path(__file__).resolve().parent / "fonts"

VOID, ICE, VOLT, CYAN, RED, STEEL = "#0A0B0E", "#E8EAED", "#F5E50A", "#00E1FF", "#FF2E4D", "#4A5160"
MUTED = "#8B93A3"
VIOLET = "#8A5CFF"


# ---------------------------------------------------------------- fuentes
class Font:
    def __init__(self, key, file, family, fallback):
        self.key, self.path, self.family, self.fallback = key, FONT_DIR / file, family, fallback
        self.tt = TTFont(self.path)
        self.cmap = self.tt.getBestCmap()
        self.upm = self.tt["head"].unitsPerEm
        self.cap = self.tt["OS/2"].sCapHeight / self.upm

    def w(self, text, size, ls=0.0):
        hm = self.tt["hmtx"]
        adv = 0
        for ch in text:
            g = self.cmap.get(ord(ch))
            if g is None:
                raise SystemExit(f"{self.family}: falta el glifo {ch!r}")
            adv += hm[g][0]
        return adv / self.upm * size + ls * max(len(text) - 1, 0)

    def face(self, chars):
        opts = subset.Options()
        opts.flavor = "woff"
        opts.layout_features = ["kern"]
        opts.name_IDs = []
        opts.notdef_outline = True
        s = subset.Subsetter(opts)
        s.populate(text="".join(sorted(set(chars))))
        tt = TTFont(self.path)
        s.subset(tt)
        buf = io.BytesIO()
        tt.flavor = "woff"
        tt.save(buf)
        b64 = base64.b64encode(buf.getvalue()).decode()
        return f"@font-face{{font-family:'{self.family}';src:url(data:font/woff;base64,{b64}) format('woff')}}"


BSD = Font("bsd", "bsd900.ttf", "OtyDisplay", "'Arial Narrow',Impact,sans-serif")
MM = Font("mm", "mm500.ttf", "OtyMono", "Consolas,Menlo,monospace")
CP = Font("cp", "cp.ttf", "OtyBody", "'Segoe UI',Helvetica,Arial,sans-serif")
FONTS = [BSD, MM, CP]

BASE_CSS = "".join(
    f".f-{f.key}{{font-family:'{f.family}',{f.fallback}}}" for f in FONTS
) + ".f-bsd{font-weight:900}"
REDUCED = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def esc(s):
    return html.escape(s, quote=False)


def finish(name, w, h, body, css, title):
    """Envuelve el cuerpo, incrusta solo los glifos usados y escribe el archivo."""
    faces = []
    for f in FONTS:
        if f".f-{f.key}" not in BASE_CSS or f"f-{f.key}" not in body:
            continue
        chars = ""
        for m in re.finditer(r'<text[^>]*class="[^"]*f-' + f.key + r'[^"]*"[^>]*>(.*?)</text>', body, re.S):
            chars += html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
        if chars:
            faces.append(f.face(chars + " "))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
        f"<title>{esc(title)}</title>"
        f"<style>{''.join(faces)}{BASE_CSS}{css}{REDUCED}</style>{body}</svg>"
    )
    (OUT / name).write_text(svg, encoding="utf-8")
    print(f"{name:<22} {len(svg.encode())/1024:6.1f} KB")


def text(x, y, s, font, size, fill, extra="", ls=0, anchor=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    l = f' letter-spacing="{ls}"' if ls else ""
    return f'<text class="f-{font.key}" x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}"{l}{a} {extra}>{esc(s)}</text>'


def brackets(x, y, w, h, L, color, sw=2, cls=""):
    d = (f"M{x} {y+L}V{y}H{x+L} M{x+w-L} {y}H{x+w}V{y+L} "
         f"M{x+w} {y+h-L}V{y+h}H{x+w-L} M{x+L} {y+h}H{x}V{y+h-L}")
    c = f' class="{cls}"' if cls else ""
    return f'<path{c} d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="square"/>'


def chip(x, y, label, bg, fg, size=13, cls=""):
    pad = 7
    w = MM.w(label, size) + pad * 2
    h = size + 10
    c = f' class="{cls}"' if cls else ""
    return (f'<g{c}><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" fill="{bg}"/>'
            + text(x + pad, y + h - 7, label, MM, size, fg) + "</g>"), w


# ---------------------------------------------------------------- rueda
def spokes(R, sw=2.0):
    """Los 8 radios, uno por elemento, empezando arriba y en sentido horario: cada uno sale del buje,
    atraviesa el aro y acaba en una bola."""
    out, hub = [], R * 0.21
    bd, br = R * 1.48, R * 0.22          # distancia al centro de la bola y su radio
    for i in range(8):
        a = math.radians(i * 45 - 90)
        c, s = math.cos(a), math.sin(a)
        out.append(f'<line x1="{hub*c:.1f}" y1="{hub*s:.1f}" x2="{(bd-br)*c:.1f}" y2="{(bd-br)*s:.1f}" stroke-width="{sw*1.6}"/>'
                   f'<circle cx="{bd*c:.1f}" cy="{bd*s:.1f}" r="{br:.1f}" fill-opacity=".14" stroke-width="{sw*1.3}"/>')
    return out


def wheel(R, sw=2.0):
    """Rueda de ocho radios con bolas en las puntas. Geometría propia, simetría de 45°.
    Llega hasta 1,7·R del centro. El color de trazo y relleno lo pone el grupo que la contiene."""
    p = [f'<circle r="{R}" fill="none" stroke-width="{sw*1.5}"/>',
         f'<circle r="{R-10}" fill="none" stroke-width="{sw*0.7}"/>',
         f'<circle r="{R*0.21:.1f}" fill-opacity=".14" stroke-width="{sw*1.3}"/>']
    return "".join(p + spokes(R, sw))


# Gira 45° con un golpe seco y se asienta: por la simetría el bucle no tiene salto.
WHEEL_CSS = (
    "@keyframes adapt{0%,78%{transform:rotate(0)}90%{transform:rotate(50deg)}95%{transform:rotate(43deg)}100%{transform:rotate(45deg)}}"
    "@keyframes adaptglow{0%,78%,100%{opacity:var(--o)}88%{opacity:var(--o2)}}"
    ".wheel{animation:adapt 3s cubic-bezier(.5,0,.2,1) infinite}"
    ".wheelglow{animation:adaptglow 3s ease-out infinite}"
)


# ---------------------------------------------------------------- banner
def banner():
    W, H = 1200, 360
    DIFF = 1.6          # difusión inicial (una sola vez), en segundos
    D, DELAY = 3.5, 2.0  # ciclo rueda + detección (s) y cuándo empieza la primera detección
    SHOW = 1.3           # cuánto se queda la visión en pantalla tras el golpe (s)
    p = lambda s: f"{s / D * 100:.2f}%"   # segundos -> % del ciclo
    name, size, ls = "OMAR TORRES", 150, 4
    base = 214
    nw = BSD.w(name, size, ls)
    x0 = (W - nw) / 2
    cap = BSD.cap * size
    w_omar = BSD.w("OMAR", size, ls)
    x_tor = x0 + BSD.w("OMAR ", size, ls) + ls
    w_tor = BSD.w("TORRES", size, ls)
    pad = 12
    b1 = (x0 - pad, base - cap - pad, w_omar + 2 * pad, cap + 2 * pad)
    b2 = (x_tor - pad, base - cap - pad, w_tor + 2 * pad, cap + 2 * pad)

    sub, ssize, sls = "DESARROLLADOR FULL STACK · IA Y AUTOMATIZACIÓN", 19, 5
    sw_ = CP.w(sub, ssize, sls)
    sx = (W - sw_) / 2
    sy = 270
    scap = CP.cap * ssize
    b3 = (sx - 12, sy - scap - 10, sw_ + 24, scap + 20)

    # rueda del banner, una vez por ciclo D: amago hacia atrás, giro de 60° y golpe seco.
    # Mientras gira, la luz recorre los radios; en el golpe (IMPACT = DELAY) salen
    # a la vez la visión y el glitch.
    # 60° no encaja con la simetría de 45° de la rueda, así que encadeno 6 giros (6 x 60 = 360)
    # en una animación de 6·D: al reiniciar vuelve a la misma posición y no hay salto.
    IMPACT = 0.3
    STEP, TURNS = 60, 6                                  # grados por giro y giros hasta dar la vuelta
    q = lambda t: f"{t / (D * TURNS) * 100:.3f}%"        # segundos -> % de la animación larga
    WD = f"{DELAY-IMPACT}s infinite both"     # retardo y repetición; la duración va aparte
    css = [
        "@keyframes badapt{" + "".join(
            f"{q(k*D)}{{transform:rotate({k*STEP}deg)}}{q(k*D+.08)}{{transform:rotate({k*STEP-6}deg)}}"
            f"{q(k*D+IMPACT)}{{transform:rotate({k*STEP+STEP+7}deg)}}{q(k*D+.38)}{{transform:rotate({k*STEP+STEP-3}deg)}}"
            f"{q(k*D+.46)}{{transform:rotate({k*STEP+STEP}deg)}}"
            for k in range(TURNS)) + "100%{transform:rotate(360deg)}}"
        # brillo suave constante; sube un poco mientras está la visión
        f"@keyframes badaptglow{{0%{{opacity:.5}}{p(IMPACT)}{{opacity:.75}}{p(IMPACT+SHOW)}{{opacity:.7}}"
        f"{p(IMPACT+SHOW+.4)},100%{{opacity:.5}}}}"
        f".bwheel{{animation:badapt {D*TURNS}s cubic-bezier(.5,0,.2,1) {DELAY-IMPACT}s infinite both}}"
        # fuerza: se encoge al coger impulso y en el golpe se hincha un poco y rebota
        f"@keyframes punch{{0%{{transform:scale(1)}}{p(.08)}{{transform:scale(.97)}}{p(IMPACT)}{{transform:scale(1.05)}}"
        f"{p(IMPACT+.1)}{{transform:scale(.99)}}{p(IMPACT+.22)},100%{{transform:scale(1)}}}}"
        f".punch{{animation:punch {D}s ease-out {WD}}}"
        # estela: dos copias que van unas centésimas por detrás y solo se ven mientras gira
        f"@keyframes trail{{0%,{p(.06)}{{opacity:0}}{p(.12)},{p(IMPACT)}{{opacity:1}}{p(IMPACT+.08)},100%{{opacity:0}}}}"
        f".trail{{animation:trail {D}s linear {WD}}}"
        f".bwT1{{animation:badapt {D*TURNS}s cubic-bezier(.5,0,.2,1) {DELAY-IMPACT+.03:.2f}s infinite both}}"
        f".bwT2{{animation:badapt {D*TURNS}s cubic-bezier(.5,0,.2,1) {DELAY-IMPACT+.06:.2f}s infinite both}}"
        f".bwheelglow{{animation:badaptglow {D}s ease-out {DELAY-IMPACT}s infinite both}}"
    ]
    # carga: mientras gira, la luz recorre los 8 radios uno tras otro; al golpear están todos
    # encendidos, aguantan lo que dura la visión y se apagan con ella
    for i in range(8):
        on = 0.02 + i * 0.035
        css.append(f"@keyframes sp{i}{{0%,{p(on)}{{opacity:0}}{p(on+.05)},{p(IMPACT+SHOW)}{{opacity:1}}"
                   f"{p(IMPACT+SHOW+.3)},100%{{opacity:0}}}}.sp{i}{{animation:sp{i} {D}s ease-out {WD}}}")
    o = []
    o.append('<defs>'
             '<clipPath id="fr"><rect width="1200" height="360" rx="14"/></clipPath>'
             '<filter id="nz" x="0" y="0" width="100%" height="100%">'
             '<feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="7"/>'
             '<feColorMatrix values="2.2 0 0 0 -1.05 0 2.2 0 0 -1.05 0 0 2.6 0 -1.1 0 0 0 0 1"/></filter>'
             '<filter id="bl" x="-10%" y="-40%" width="120%" height="180%"><feGaussianBlur stdDeviation="10"/></filter>'
             '<filter id="wg" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="7"/></filter>'
             '<filter id="sg" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="4" result="b"/>'
             '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
             '<radialGradient id="vg" cx=".5" cy=".5" r=".75"><stop offset=".55" stop-color="#000" stop-opacity="0"/>'
             '<stop offset="1" stop-color="#000" stop-opacity=".55"/></radialGradient>'
             f'<clipPath id="s1"><rect x="0" y="{base-cap*0.78:.0f}" width="1200" height="24"/></clipPath>'
             f'<clipPath id="s2"><rect x="0" y="{base-cap*0.36:.0f}" width="1200" height="15"/></clipPath>'
             f'<clipPath id="s3"><rect x="0" y="{base-cap*0.12:.0f}" width="1200" height="9"/></clipPath>'
             '</defs>')
    o.append('<g clip-path="url(#fr)">')
    o.append(f'<rect width="1200" height="360" fill="{VOID}"/>')

    # rueda de fondo, visible pero por detrás del nombre
    # va en el mismo ciclo que la detección: cada giro dispara el efecto de visión
    WR = 100                # con las bolas llega a 1,7·R = ~170 px del centro: cabe en los 360 de alto
    wb = wheel(WR, 2.0)
    o.append('<g transform="translate(600 182)"><g class="punch">'
             f'<g class="trail" opacity="0" stroke="{CYAN}" fill="{CYAN}">'
             f'<g opacity=".22"><g class="bwT1">{wb}</g></g><g opacity=".1"><g class="bwT2">{wb}</g></g></g>'
             f'<g class="halo" opacity=".35" filter="url(#wg)" stroke="{CYAN}" fill="{CYAN}"><g class="bwheel">{wb}</g></g>'
             f'<g class="bwheelglow" stroke="{CYAN}" fill="{CYAN}"><g class="bwheel">{wb}</g></g>'
             f'<g stroke="#B8FAFF" fill="#B8FAFF" filter="url(#sg)"><g class="bwheel">'
             + "".join(f'<g class="sp{i}" opacity="0">{sp}</g>' for i, sp in enumerate(spokes(WR, 2.0)))
             + '</g></g></g></g>')

    # nombre: copia borrosa (difusión) + nítida
    def name_text(fill, extra=""):
        return text(x0, base, name, BSD, size, fill, extra, ls=ls)
    o.append(f'<g class="blur" opacity="0" filter="url(#bl)">{name_text(ICE)}</g>')
    o.append(f'<g class="sharp">{name_text(ICE)}</g>')
    subt = text(sx, sy, sub, CP, ssize, ICE, 'opacity=".75"', ls=sls)
    o.append(f'<g class="sharp">{subt}</g>')

    # glitch: cada corte tapa su franja y la vuelve a pintar desplazada, con fantasma de color
    def slice_(clip, ghost, gx):
        g = name_text(ghost, 'transform="translate(%d 0)"' % gx)
        return (f'<g clip-path="url(#{clip})"><rect x="0" y="0" width="1200" height="360" fill="{VOID}"/>'
                f'<g class="tx">{g}{name_text(ICE)}</g></g>')
    o.append(f'<g class="gl1" opacity="0">{slice_("s1", RED, 9)}{slice_("s3", VIOLET, -7)}</g>')
    o.append(f'<g class="gl2" opacity="0">{slice_("s2", RED, -10)}</g>')

    # cajas de detección (aparecen y se van en cada ciclo)
    def box(b, cls):
        x, y, w, h = b
        return (f'<g class="{cls}"><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{CYAN}" fill-opacity=".05" '
                f'stroke="{CYAN}" stroke-opacity=".6" stroke-width="1.2" pathLength="100" stroke-dasharray="100" class="draw"/>'
                + brackets(round(x), round(y), round(w), round(h), 16, CYAN, 2.4) + "</g>")
    o.append(box(b1, "b1"))
    o.append(box(b2, "b2"))
    o.append(box(b3, "b3"))
    c1, _ = chip(b1[0], b1[1] - 23, "nombre 0.98", CYAN, VOID, cls="c1")
    c2, _ = chip(b2[0], b2[1] - 23, "apellido 0.97", CYAN, VOID, cls="c2")
    c3, _ = chip(b3[0], b3[1] + b3[3], "rol 0.96", CYAN, VOID, cls="c3")
    o += [c1, c2, c3]

    # malla transitoria (solo mientras detecta)
    def corners(b):
        x, y, w, h = b
        return {"tl": (x, y), "tr": (x + w, y), "bl": (x, y + h), "br": (x + w, y + h)}
    k1, k2, k3 = corners(b1), corners(b2), corners(b3)
    setA = [(k1["tr"], k2["tl"]), (k1["bl"], k3["tl"]), (k2["br"], k3["tr"])]
    setB = [(k1["br"], k3["tr"]), (k2["bl"], k3["tl"]), (k1["tl"], k2["tr"])]

    def mesh(pairs, cls):
        g = [f'<g class="{cls}" opacity="0">']
        for (ax, ay), (bx, by) in pairs:
            d = math.hypot(bx - ax, by - ay)
            mx, my = (ax + bx) / 2, (ay + by) / 2
            g.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{ICE}" stroke-opacity=".55" stroke-width="1"/>')
            for px, py in ((ax, ay), (bx, by)):
                g.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="none" stroke="{ICE}" stroke-width="1.2"/>')
            if d > 120:  # en líneas cortas la cifra pisa las etiquetas
                g.append(text(mx + 6, my - 6, f"d={d:.0f}", MM, 11, ICE, 'opacity=".75"'))
        g.append("</g>")
        return "".join(g)
    o.append(mesh(setA, "mA"))
    o.append(mesh(setB, "mB"))

    # ruido de difusión (solo al cargar)
    o.append(f'<g class="noise" opacity="0"><rect class="jit" x="-30" y="-30" width="1260" height="420" filter="url(#nz)"/></g>')
    o.append('<rect width="1200" height="360" fill="url(#vg)"/>')

    # HUD
    o.append(f'<path d="M30 64V30h34M1136 30h34v34M30 296v34h34M1136 330h34v-34" fill="none" stroke="{ICE}" stroke-opacity=".45" stroke-width="1.5"/>')
    o.append(f'<circle class="rec" cx="56" cy="52" r="5" fill="{RED}"/>')
    o.append(text(70, 57, "REC", MM, 13, RED))
    o.append(text(112, 57, "00:00:12:07", MM, 13, MUTED))
    o.append(text(1144, 57, "makima32", MM, 13, MUTED, anchor="end"))
    o.append("</g>")
    o.append(f'<rect x=".75" y=".75" width="1198.5" height="358.5" rx="13.5" fill="none" stroke="{STEEL}" stroke-opacity=".6" stroke-width="1.5"/>')

    def kf(name, frames):
        css.append(f"@keyframes {name}{{{frames}}}")

    # ---- difusión: una vez, 8 pasos
    st = "animation-timing-function:steps(8,end)"
    kf("noise", f"0%{{opacity:.92;{st}}}100%{{opacity:0}}")
    kf("blur", f"0%{{opacity:1;{st}}}100%{{opacity:0}}")
    kf("sharp", f"0%{{opacity:0;{st}}}100%{{opacity:1}}")
    kf("jit", "0%{transform:translate(0,0)}25%{transform:translate(-9px,6px)}50%{transform:translate(7px,-4px)}75%{transform:translate(-4px,-8px)}")

    # ---- detección, en segundos desde el golpe de la rueda: las tres cajas entran casi juntas,
    # aguantan hasta SHOW y se van hasta el siguiente giro
    HOLD, OUT = SHOW, SHOW + 0.2
    def lock(i, a, dur=.25):
        kf(f"lb{i}", f"0%,{p(a)}{{opacity:0}}{p(a+.01)},{p(HOLD)}{{opacity:1}}{p(OUT)},100%{{opacity:0}}")
        kf(f"lb{i}d", f"0%,{p(a)}{{stroke-dashoffset:100}}{p(a+dur)},100%{{stroke-dashoffset:0}}")
        kf(f"lb{i}c", f"0%,{p(a+dur)}{{opacity:0}}{p(a+dur+.01)},{p(HOLD)}{{opacity:1}}{p(OUT)},100%{{opacity:0}}")
        cyc = f"{D}s linear {DELAY}s infinite both"
        css.append(f".b{i}{{animation:lb{i} {cyc}}}.b{i} .draw{{animation:lb{i}d {D}s ease-out {DELAY}s infinite both}}"
                   f".c{i}{{animation:lb{i}c {cyc}}}")
    lock(1, 0); lock(2, .08); lock(3, .16)

    # malla: parpadeo alterno a ~8 fps mientras detecta
    fa, fb = ["0%{opacity:0}"], ["0%{opacity:0}"]
    t, on = 0.05, True
    while t < SHOW - 0.1:
        fa.append(f"{p(t)}{{opacity:{1 if on else 0}}}")
        fb.append(f"{p(t)}{{opacity:{0 if on else 1}}}")
        on = not on
        t += 0.12
    fa.append(f"{p(t)},100%{{opacity:0}}"); fb.append(f"{p(t)},100%{{opacity:0}}")
    css.append("@keyframes mA{" + "".join(fa) + "}@keyframes mB{" + "".join(fb) + "}")
    css.append(f".mA{{animation:mA {D}s steps(1,end) {DELAY}s infinite both}}.mB{{animation:mB {D}s steps(1,end) {DELAY}s infinite both}}")

    # glitch a la vez que la visión: entra con el golpe de la rueda y da un tirón al irse
    gl = lambda a, b: f"{p(a)}{{opacity:1}}{p(b)}{{opacity:0}}"
    kf("gl1", f"0%{{opacity:0}}{gl(.02, .32)}{gl(SHOW-.2, SHOW+.05)}100%{{opacity:0}}")
    kf("gl2", f"0%{{opacity:0}}{gl(.1, .36)}{gl(SHOW-.15, SHOW+.1)}100%{{opacity:0}}")
    kf("rec", "0%,49%{opacity:1}50%,100%{opacity:.15}")
    kf("tx", "0%{transform:translateX(-26px)}25%{transform:translateX(19px)}50%{transform:translateX(-9px)}75%{transform:translateX(31px)}")
    once = f"{DIFF}s linear both"
    css.append(
        f".noise{{animation:noise {once}}}.jit{{animation:jit .32s steps(1,end) infinite}}"
        f".blur{{animation:blur {once}}}.sharp{{animation:sharp {once}}}"
        f".gl1{{animation:gl1 {D}s steps(1,end) {DELAY}s infinite both}}.gl2{{animation:gl2 {D}s steps(1,end) {DELAY}s infinite both}}"
        ".tx{animation:tx .5s steps(1,end) infinite}"
        ".rec{animation:rec 1.2s steps(1,end) infinite}"
    )
    finish("banner.svg", W, H, "".join(o), "".join(css),
           "Omar Torres. Desarrollador full stack enfocado en IA y automatización.")


# ---------------------------------------------------------------- terminal
def terminal():
    W, H, T = 900, 58, 14
    size = 17
    lines = [
        ("> ", "cargando perfil: makima32", ICE),
        ("> ", "full stack: java · spring boot · react", ICE),
        ("> ", "automatización: n8n · python · fastapi", ICE),
        ("> ", "ia: agentes · llms · rag", ICE),
    ]
    cw = MM.w("a", size)
    o = [f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="8" fill="{VOID}" stroke="{STEEL}" stroke-opacity=".7"/>',
         f'<circle cx="22" cy="{H/2}" r="4" fill="{RED}"/>']
    css = []
    x0, y = 40, 35
    n = len(lines)
    for i, (pfx, body, col) in enumerate(lines):
        full = pfx + body
        tw = MM.w(full, size)
        k = len(full)
        last = i == n - 1
        s = i * 100 / n
        span = 100 / n
        hid = "" if last else ' opacity="0"'
        o.append(f'<g class="ln{i}"{hid}>'
                 f'<text class="f-mm" x="{x0}" y="{y}" font-size="{size}" fill="{col}">'
                 f'<tspan fill="{CYAN}">{esc(pfx)}</tspan>{esc(body)}</text>'
                 f'<g class="cv{i}" transform="translate({tw:.1f} 0)">'
                 f'<rect x="{x0}" y="10" width="{W-x0-10}" height="38" fill="{VOID}"/>'
                 f'<rect class="cur" x="{x0+2}" y="{y-15}" width="{cw*0.9:.1f}" height="19" fill="{CYAN}"/></g></g>')
        a, b, c, d = s, s + span * 0.42, s + span * 0.82, s + span * 0.97
        css.append(f"@keyframes ln{i}{{0%,{a:.2f}%{{opacity:0}}{a+0.01:.2f}%,{d:.2f}%{{opacity:1}}{d+0.01:.2f}%,100%{{opacity:0}}}}"
                   f"@keyframes cv{i}{{0%,{a:.2f}%{{transform:translateX(0);animation-timing-function:steps({k},end)}}"
                   f"{b:.2f}%,{c:.2f}%{{transform:translateX({tw:.1f}px);animation-timing-function:steps({k},end)}}"
                   f"{d:.2f}%,100%{{transform:translateX(0)}}}}"
                   f".ln{i}{{animation:ln{i} {T}s linear infinite}}.cv{i}{{animation:cv{i} {T}s linear infinite}}")
    css.append("@keyframes cur{0%,49%{opacity:1}50%,100%{opacity:0}}.cur{animation:cur .9s steps(1,end) infinite}")
    finish("terminal.svg", W, H, "".join(o), "".join(css),
           "Cargando perfil: makima32. Full stack: Java, Spring Boot, React. Automatización: n8n, Python, FastAPI. IA: agentes, LLMs, RAG.")


# ---------------------------------------------------------------- tarjetas
def wrap(s, font, size, maxw):
    out, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if font.w(t, size) > maxw and cur:
            out.append(cur)
            cur = word
        else:
            cur = t
    out.append(cur)
    return out


def card(file, idx, title, label, desc, stack, status, scol, delay):
    W, H = 600, 250
    o, css = [], []
    o.append(f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="10" fill="{VOID}" stroke="{STEEL}" stroke-opacity=".6"/>')
    o.append('<defs><linearGradient id="sc" x1="0" y1="0" x2="0" y2="1">'
             f'<stop offset="0" stop-color="{CYAN}" stop-opacity="0"/><stop offset=".85" stop-color="{CYAN}" stop-opacity=".10"/>'
             f'<stop offset="1" stop-color="{CYAN}" stop-opacity=".45"/></linearGradient>'
             f'<clipPath id="cc"><rect x="16" y="16" width="{W-32}" height="{H-32}"/></clipPath></defs>')
    o.append(f'<g clip-path="url(#cc)"><rect class="scan" x="16" y="-70" width="{W-32}" height="70" fill="url(#sc)"/></g>')
    o.append(f'<g class="lock"><rect x="16" y="16" width="{W-32}" height="{H-32}" fill="{CYAN}" fill-opacity=".03" stroke="{CYAN}" stroke-opacity=".28"/>'
             + brackets(16, 16, W - 32, H - 32, 18, CYAN, 2.4) + "</g>")
    c, cwid = chip(16, 16, f"obj_{idx:02d} · {label}", CYAN, VOID, size=13, cls="tag")
    o.append(c)
    o.append(text(W - 34, 33, status, MM, 12, scol, anchor="end"))
    o.append(text(36, 96, title, BSD, 50, ICE, ls=1.5))
    y = 130
    for ln in wrap(desc, CP, 17.5, W - 72):
        o.append(text(36, y, ln, CP, 17.5, ICE, 'opacity=".8"'))
        y += 24
    # stack
    x = 36
    for j, s in enumerate(stack):
        if j:
            o.append(text(x + 10, H - 34, "/", MM, 12, CYAN))
            x += 32
        o.append(text(x, H - 34, s.upper(), MM, 12, MUTED))
        x += MM.w(s.upper(), 12)
    css.append("@keyframes lock{0%{opacity:0;transform:scale(1.045)}55%{opacity:1}100%{opacity:1;transform:scale(1)}}"
               f".lock{{transform-origin:{W/2}px {H/2}px;animation:lock .7s cubic-bezier(.2,.8,.2,1) {delay}s both}}"
               "@keyframes tag{0%,99%{opacity:0}100%{opacity:1}}"
               f".tag{{animation:tag {delay+0.55}s steps(1,end) both}}"
               "@keyframes scan{0%,70%{transform:translateY(0)}100%{transform:translateY(320px)}}"
               f".scan{{animation:scan 7s cubic-bezier(.4,0,.6,1) {delay+1}s infinite}}")
    finish(file, W, H, "".join(o), "".join(css), f"{title}. {desc} Stack: {', '.join(stack)}.")


# ---------------------------------------------------------------- divisor y pie
def divider():
    W, H = 1200, 30
    o = ['<defs><linearGradient id="ln" x1="0" x2="1">'
         f'<stop offset="0" stop-color="{CYAN}" stop-opacity="0"/><stop offset=".6" stop-color="{CYAN}" stop-opacity=".7"/>'
         f'<stop offset="1" stop-color="{CYAN}"/></linearGradient>'
         '<linearGradient id="lr" x1="1" x2="0">'
         f'<stop offset="0" stop-color="{CYAN}" stop-opacity="0"/><stop offset=".6" stop-color="{CYAN}" stop-opacity=".7"/>'
         f'<stop offset="1" stop-color="{CYAN}"/></linearGradient>'
         '<linearGradient id="gl" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
         '<stop offset=".5" stop-color="#fff" stop-opacity=".95"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
         '<clipPath id="c"><rect x="0" y="13.5" width="1200" height="3"/></clipPath></defs>',
         '<rect x="0" y="14.25" width="572" height="1.5" fill="url(#ln)"/>',
         '<rect x="628" y="14.25" width="572" height="1.5" fill="url(#lr)"/>',
         '<g clip-path="url(#c)"><rect class="sh" x="0" y="13.5" width="140" height="3" fill="url(#gl)"/></g>',
         brackets(588, 3, 24, 24, 7, CYAN, 1.8),
         f'<rect class="dot" x="596" y="11" width="8" height="8" fill="{VOLT}"/>']
    css = ("@keyframes sh{from{transform:translateX(-160px)}to{transform:translateX(1200px)}}.sh{animation:sh 4s linear infinite}"
           "@keyframes dot{0%,60%{opacity:1}61%,72%{opacity:.1}73%,100%{opacity:1}}.dot{animation:dot 2.2s steps(1,end) infinite}")
    finish("divider.svg", W, H, "".join(o), css, "separador")


def footer():
    W, H = 1200, 150
    o = [f'<rect x="0" y="0" width="1200" height="1.5" fill="{STEEL}" opacity=".7"/>',
         f'<g transform="translate(600 78)"><g class="wheelglow" style="--o:.55;--o2:1" stroke="{CYAN}" fill="{CYAN}">'
         f'<g class="wheel">{wheel(34, 1.1)}</g></g></g>',
         text(56, 84, "■ fin de la transmisión", MM, 13, MUTED),
         text(1144, 84, "makima32 · 2026", MM, 13, MUTED, anchor="end")]
    finish("footer.svg", W, H, "".join(o), WHEEL_CSS, "Fin de la transmisión.")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    banner()
    terminal()
    divider()
    footer()
    card("card-zero.svg", 1, "ZERO SYSTEM", "asistente_ia · 0.99",
         "Asistente de escritorio por voz, texto e imagen que usa herramientas y recuerda conversaciones. Corre entero en local.",
         ["Python", "FastAPI", "LM Studio", "ChromaDB", "Electron"], "● EN DESARROLLO", RED, 0.0)
    card("card-ilrituale.svg", 2, "IL RITUALE", "app_restaurante · 0.97",
         "Restaurante completo: carta, carrito y pedidos para clientes, y un panel con roles para cocina y administración.",
         ["Java 17", "Spring Boot", "Security + JWT", "React", "MariaDB"], "REPO ↗", VOLT, 0.25)
    card("card-smartdesk.svg", 3, "SMARTDESK IT", "soporte_ia · 0.95",
         "Soporte de primer nivel con IA local: lee la incidencia y la captura, intenta resolverla y, si no puede, la escala en GLPI.",
         ["n8n", "GLPI", "LM Studio", "Pinecone", "Docker"], "REPO ↗", VOLT, 0.5)
    card("card-n8n.svg", 4, "AUTOMATIZACIONES N8N", "automatización · 0.96",
         "Varios flujos en n8n: extrae noticias, analiza su sentimiento (ahora sobre política, para clase) y propone ideas de vídeos y TikToks sobre un tema.",
         ["n8n", "Python", "FastAPI", "pandas", "Docker"], "● EN CURSO", CYAN, 0.75)
