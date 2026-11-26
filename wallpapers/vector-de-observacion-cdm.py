#!/usr/bin/env python3
"""La «tabla periódica» del vector de observación, como fondo de pantalla.

Lee `persona/vector.gd` (NOMBRES, RANGOS, CALCULADAS, MODULOS, CADENA,
EN_DEFAULT) y los `CELDAS` de cada módulo `persona/vo/vo_*.gd`, arma un HTML
de 1920×1080 y lo fotografía con chromium headless.

    python3 -I .claude/skills/tabla-periodica-vo/fondo.py            # chequeo
    python3 -I .claude/skills/tabla-periodica-vo/fondo.py --render   # /tmp/vo-cdm/vo.png
    python3 -I .claude/skills/tabla-periodica-vo/fondo.py --aplicar  # respaldo, copia y hyprpaper

Solo usa la biblioteca estándar.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import os
import zipfile
from pathlib import Path

# El juego: JUEGO=<checkout de cadena-de-mando>; sin él, el principal. (Nació como skill del juego,
# .claude/skills/tabla-periodica-vo/fondo.py; acá vive el que dibuja el fondo.)
ROOT = Path(os.environ.get("JUEGO") or Path.home() / "Dev/SyV/cadena-de-mando")
VECTOR = ROOT / "persona/vector.gd"
BOT = ROOT / "mapas/pelotero/aprendizaje/bot.gd"
MODELO = ROOT / "mapas/pelotero/aprendizaje/capitulo-i.zip"
TMP = Path("/tmp/vo-cdm")
HTML = TMP / "vo.html"
PNG = TMP / "vo.png"
DESTINO = Path(__file__).resolve().parent / "vector-de-observacion-cdm.png"
HYPRPAPER = Path.home() / ".config/hypr/hyprpaper.conf"
# El monitor del VO se busca por su descripción, no por el conector: el
# conector (HDMI-A-1 o -2) cambia si se cambian los cables.
MONITOR_VO = "AOC"  # el derecho; Gabriel lo eligió el 2026-11-25

# Las celdas que el bot del Pelotero llena de verdad: las que `armar` saca de
# las claves de la foto que arma `mapas/pelotero/aprendizaje/bot.gd` (estado,
# pies, rumbo, velocidad, pendiente, caminata, orden, marca, control, deuda,
# captura, perdido, ganado, anterior). Los demás módulos corren, pero sin su
# clave en la foto devuelven el default. Se escribe a mano: el chequeo exige
# que todas estén calculadas por `vector.gd` o por un módulo.
LLENA_PELOTERO = {1, 2, 32, 33, 34, 35, 43, 44, 45, 46, 47, 48, 49, 60}

# La memoria ACORDADA por Gabriel el 2026-11-25. Es diseño: el código sigue en
# una sola foto de 64 (get_obs de bot.gd). Saltos de Fibonacci en ticks de 0,1 s.
SALTOS_DENSOS = [0, 1, 2]  # las 64 celdas
SALTOS_LEJANOS = [3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610]  # solo LARGA
# Las 15 de la memoria larga, en el orden acordado.
LARGA = [48, 46, 60, 1, 47, 43, 44, 49, 2, 59, 36, 38, 25, 26, 27]
# Cómo viaja cada una en las pasadas lejanas: 25 y 26 se recalculan desde la
# pose actual (Godot guarda el punto del ping) y van crudas; la 27 cruda es
# propuesta abierta; las demás van como presente − pasada.
RECALCULADAS = {25, 26}
CRUDA_PROPUESTA = {27}
BYTES_B64, MICROS = "1 984 B", "~42 µs"
MEM = "#f2f5fa"

P = {  # un color por puerto
    "propio": "#e8b04a", "antena": "#5ec4b6", "mirada": "#58a6e8", "cono": "#7b8cf0",
    "amenaza": "#e86a6a", "objetivo": "#e85c8f", "suelo": "#8fae5d", "formacion": "#6fbf73",
    "refuerzo": "#d9c94a", "instruccion": "#f08a3c", "cadena": "#4fd1e0", "iniciativa": "#b59cf0",
    "vigor": "#a9b8cc",
}
NOMBRE_PUERTO = {
    "propio": "propio", "antena": "antena", "mirada": "mirada", "cono": "cono",
    "amenaza": "alerta y combate", "objetivo": "objetivo", "suelo": "movimiento",
    "formacion": "formación", "refuerzo": "cobro", "instruccion": "instrucción",
    "cadena": "cadena", "iniciativa": "iniciativa", "vigor": "vigor",
}

# El layout: (id, título, celdas, puerto, forma). La forma «fila» pone las
# celdas en una fila; «cono» y «cadena» son grillas. El rótulo de cada baldosa
# sale de NOMBRES; el título de la tarjeta es a mano y el chequeo compara.
G = [
    ("propio", "propio", [0, 1, 2], "propio", "fila"),
    ("antena", "antena · 2 m", [3, 4], "antena", "fila"),
    ("cuello", "cuello", [5], "mirada", "fila"),
    ("mirada", "mirada · línea a 40 m", [6, 7, 8, 9, 10], "mirada", "fila"),
    ("foco", "foco", [23, 24], "mirada", "fila"),
    ("cono", "cono · mira al suelo", list(range(11, 23)), "cono", "cono"),
    ("alerta", "alerta · ping", [25, 26, 27], "amenaza", "fila"),
    ("objetivo", "objetivo", [28, 29, 30, 31], "objetivo", "fila"),
    ("apunte", "apunte", [40, 41, 42], "amenaza", "fila"),
    ("cobro", "cobro anterior", [43, 44], "refuerzo", "fila"),
    ("intencion", "intención", [49], "propio", "fila"),
    ("movimiento", "movimiento", [32, 33, 34, 35], "suelo", "fila"),
    ("formacion", "formación · lo que pide", [36, 37, 38, 39], "formacion", "fila"),
    ("instruccion", "instrucción", [45, 46, 47, 48], "instruccion", "fila"),
    ("iniciativa", "iniciativa", [59], "iniciativa", "fila"),
    ("tiempo", "tiempo", [60], "instruccion", "fila"),
    ("cadena", "cadena de mando", list(range(50, 59)), "cadena", "cadena"),
    ("vigor", "vigor", [61, 62, 63], "vigor", "fila"),
]
# Las filas de la lámina, de arriba abajo. Una lista dentro de una fila es una
# columna de filas (al lado del cono).
FILAS = [
    ["propio", "antena", "cuello", "mirada", "foco"],
    ["cono", [["alerta", "objetivo"], ["apunte", "cobro", "intencion"]]],
    ["movimiento", "formacion", "instruccion", "iniciativa", "tiempo"],
    ["cadena", "vigor", "memoria"],
]
CONO_COLS = [("centro", "0–30° · 21 m"), ("medio", "30–45° · 13 m"), ("costado", "45–60° · 8 m")]
CADENA_GRUPOS = ["sargento", "aliado 1", "aliado 2"]
RANGO_TXT = {"_PAR": "±", "_MEDIO": "+1", "_NEG": "−1"}
# Las de niveles discretos (wiki del VO y fichas): identidad, estado, identidad
# del objetivo, formación y orden. Llevan un rombo gris en vez del rango.
DISCRETAS = {0, 1, 31, 36, 48}
# Cómo viaja cada celda de la memoria larga, abajo a la derecha de la baldosa.
VIAJE = {"delta": "Δ", "recalc": "↻", "propuesta": "?"}
TW, TH = 108, 86


def lista(texto: str, nombre: str) -> str:
    m = re.search(rf"const {nombre}\b[^=]*=\s*([\[{{])(.*?)[\]}}]\n", texto, re.S)
    if not m:
        sys.exit(f"no encuentro {nombre} en {VECTOR.relative_to(ROOT)}")
    return m.group(2)


def enteros(s: str) -> list[int]:
    return [int(x) for x in re.findall(r"-?\d+", re.sub(r"#.*", "", s))]


def leer_vector() -> dict:
    t = VECTOR.read_text(encoding="utf-8")
    nombres = re.findall(r'"([^"]*)"', lista(t, "NOMBRES"))
    rangos = re.findall(r"_PAR|_MEDIO|_NEG", re.sub(r"#.*", "", lista(t, "RANGOS")))
    en_default = {int(k): v for k, v in re.findall(r"(\d+):\s*\"([^\"]*)\"", lista(t, "EN_DEFAULT"))}
    fuente: dict[int, str] = {}
    for c in enteros(lista(t, "CALCULADAS")):
        fuente[c] = "vector.gd"
    for rel in re.findall(r'preload\("([^"]+)"\)', lista(t, "MODULOS")):
        mod = (VECTOR.parent / rel)
        for c in enteros(lista(mod.read_text(encoding="utf-8"), "CELDAS")):
            fuente[c] = mod.name
    for c in enteros(lista(t, "CADENA")):
        fuente.setdefault(c, "vector.gd")
    tamano = int(re.search(r"const TAMANO := (\d+)", t).group(1))
    return {"nombres": nombres, "rangos": rangos, "en_default": en_default, "fuente": fuente, "tamano": tamano}


def pasos_modelo() -> int | None:
    try:
        return int(json.loads(zipfile.ZipFile(MODELO).read("data")).get("num_timesteps", 0))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return None


def obs_del_bot() -> str:
    m = re.search(r"func get_obs\(\)[^\n]*\n\s*return (.+)", BOT.read_text(encoding="utf-8"))
    return m.group(1).strip() if m else "?"


def chequear(v: dict) -> list[str]:
    malo = []
    n = v["tamano"]
    if len(v["nombres"]) != n:
        malo.append(f"NOMBRES tiene {len(v['nombres'])}, TAMANO dice {n}")
    if len(v["rangos"]) != n:
        malo.append(f"RANGOS tiene {len(v['rangos'])}, TAMANO dice {n}")
    vistas = [c for _, _, cs, *_ in G for c in cs]
    for c in range(n):
        k = vistas.count(c)
        if k != 1:
            malo.append(f"celda {c:02d}: {k} baldosas")
    for c in range(n):
        if c not in v["fuente"] and c not in v["en_default"]:
            malo.append(f"celda {c:02d}: ni calculada ni en EN_DEFAULT")
    for c in LLENA_PELOTERO - set(v["fuente"]):
        malo.append(f"LLENA_PELOTERO tiene {c:02d}, que nadie calcula")
    ids = [x for f in FILAS for x in f if isinstance(x, str)] + [x for f in FILAS for col in f if isinstance(col, list) for r in col for x in r]
    if sorted(ids) != sorted([g[0] for g in G] + ["memoria"]):
        malo.append("FILAS no tiene cada tarjeta de G una vez")
    for _, titulo, cs, *_ in G:
        if titulo.startswith(("cono", "cadena")):
            continue
        for c in cs:
            pref = v["nombres"][c].split(":")[0].lower() if c < len(v["nombres"]) else ""
            if ":" in v["nombres"][c] and not titulo.startswith(pref.split()[0]):
                malo.append(f"celda {c:02d} «{v['nombres'][c]}» en la tarjeta «{titulo}»")
    if len(LARGA) != 15 or len(set(LARGA)) != 15 or not set(LARGA) <= set(range(n)):
        malo.append(f"LARGA debería tener 15 celdas distintas: {LARGA}")
    if n * len(SALTOS_DENSOS) + len(LARGA) * len(SALTOS_LEJANOS) != 372:
        malo.append("la memoria acordada ya no suma 372")
    if "_observacion" not in obs_del_bot():
        malo.append(f"get_obs del bot ya no devuelve _observacion: {obs_del_bot()}")
    return malo


def rotulo(nombre: str) -> str:
    resto = nombre.split(":", 1)[1].strip() if ":" in nombre else nombre
    return resto[0].lower() + resto[1:]


def estado(c: int, v: dict) -> str:
    if c in LARGA:
        return "larga"
    return "def" if c in v["en_default"] else "base"


def marca_memoria(c: int) -> str:
    if c not in LARGA:
        return ""
    como = VIAJE["recalc"] if c in RECALCULADAS else VIAJE["propuesta"] if c in CRUDA_PROPUESTA else VIAJE["delta"]
    return f'<span class="mm">{como}</span>'


def baldosa(c: int, v: dict, color: str, lab: str | None = None, w: int | None = None) -> str:
    e = estado(c, v)
    rg = '<span class="rg dis">◆</span>' if c in DISCRETAS else f'<span class="rg">{RANGO_TXT[v["rangos"][c]]}</span>'
    titulo = v["en_default"].get(c, v["fuente"].get(c, ""))
    lab = lab if lab is not None else rotulo(v["nombres"][c])
    return (f'<div class="tile {e}" style="--c:{color};width:{w or TW}px" title="{html.escape(titulo)}">'
            f'<span class="n">{c:02d}</span>{rg}'
            f'<span class="l">{html.escape(lab)}</span>{marca_memoria(c)}</div>')


def cuerpo(forma: str, cs: list[int], color: str, v: dict) -> str:
    if forma == "fila":
        ancho = {49: 150}
        return '<div class="row">' + "".join(baldosa(c, v, color, w=ancho.get(c)) for c in cs) + "</div>"
    if forma == "cono":
        h = '<table class="mx"><tr><td></td>' + "".join(
            f'<th colspan="2">{a}<small>{b}</small></th>' for a, b in CONO_COLS) + "</tr>"
        for lado, base in (("der", 11), ("izq", 17)):
            h += f'<tr><th class="rl">{lado}</th>' + "".join(
                f"<td>{baldosa(c, v, color)}</td>" for c in range(base, base + 6)) + "</tr>"
        return h + "</table>"
    if forma == "cadena":
        grupos = []
        for i, quien in enumerate(CADENA_GRUPOS):
            base = 50 + 3 * i
            labs = ["intención", "mirada ángulo", "mirada rol"]
            grupos.append(f'<div class="sub"><h3>{quien}</h3><div class="row">'
                          + "".join(baldosa(base + j, v, color, labs[j]) for j in range(3)) + "</div></div>")
        return '<div class="subs">' + "".join(grupos) + "</div>"
    raise ValueError(forma)


def fuentes(cs: list[int], v: dict) -> str:
    fs = []
    for c in cs:
        f = "EN_DEFAULT" if c in v["en_default"] else v["fuente"].get(c, "?")
        if f not in fs:
            fs.append(f)
    return " · ".join(fs)


def tarjeta_memoria(n: int) -> str:
    d, l = len(SALTOS_DENSOS), len(SALTOS_LEJANOS)
    total = n * d + len(LARGA) * l
    return (f'<section class="card memo"><h2>memoria acordada<span class="src">diseño</span></h2>'
            f'<div class="cu"><span><b>{n}×{d}</b> densas · saltos 0, 1, 2</span><em>{n * d}</em>'
            f'<span><b>{len(LARGA)}×{l}</b> lejanas · 3 … {SALTOS_LEJANOS[-1]}</span><em>{len(LARGA) * l}</em>'
            f'<span class="t">por bot y tick</span><em class="t">{total}</em></div>'
            f'<p>{BYTES_B64} en base64 · {MICROS} estimados · todavía no corre</p></section>')


def linea_saltos() -> str:
    import math
    ancho = 1500
    todos = SALTOS_DENSOS + SALTOS_LEJANOS
    pts = []
    for s_ in todos:
        x = ancho * math.log1p(s_) / math.log1p(todos[-1])
        cls = "dot" if s_ in SALTOS_DENSOS else "dot rala"
        pts.append(f'<div class="{cls}" style="left:{x:.0f}px"><b></b><span>{s_}</span></div>')
    return f'<div class="mem" style="width:{ancho}px">' + "".join(pts) + "</div>"


def armar_html(v: dict) -> str:
    n = v["tamano"]
    llenas = sum(1 for c in range(n) if estado(c, v) == "llena")
    pasos = pasos_modelo()
    corrida = ("sin modelo entrenado" if pasos is None else
               f"{MODELO.name}: {pasos:,} pasos".replace(",", " ") + (" · sin corrida entrenada" if pasos == 0 else ""))
    tarjetas = {i: (t, cs, p, forma) for i, t, cs, p, forma in G}

    def tarjeta(i: str) -> str:
        if i == "memoria":
            return tarjeta_memoria(n)
        t, cs, p, forma = tarjetas[i]
        src = f'<span class="src">{fuentes(cs, v)}</span>' if len(cs) > 1 else ""
        return (f'<section class="card" style="--c:{P[p]}" title="{fuentes(cs, v)}"><h2>{t}{src}</h2>'
                f"{cuerpo(forma, cs, P[p], v)}</section>")

    def fila(xs: list) -> str:
        return '<div class="fila">' + "".join(
            tarjeta(x) if isinstance(x, str) else '<div class="col">' + "".join(fila(r) for r in x) + "</div>"
            for x in xs) + "</div>"

    cards = '<main>' + "".join(fila(f) for f in FILAS) + "</main>"
    leyenda = "".join(f'<span class="lg"><i style="background:{c}"></i>{NOMBRE_PUERTO[k]}</span>' for k, c in P.items())
    return f"""<!doctype html><meta charset=utf-8><style>
*{{box-sizing:border-box;margin:0}}
body{{position:relative;width:1920px;height:1080px;background:radial-gradient(ellipse at 30% 20%,#161b26,#0b0d12 70%);color:#c9ced8;font-family:"DejaVu Sans",sans-serif;overflow:hidden}}
header{{position:absolute;left:70px;right:70px;top:36px;display:flex;align-items:baseline;gap:28px}}
h1{{font-size:30px;font-weight:600;color:#eef1f6;letter-spacing:.5px}}
.eq{{font:500 22px "DejaVu Sans Mono",monospace;color:#8a93a6}} .eq b{{color:#eef1f6}}
.der{{margin-left:auto;font-size:14px;color:#7f889b;text-align:right;line-height:1.4}} .der b{{color:#eef1f6;font-weight:600}}
main{{position:absolute;left:70px;top:112px;display:flex;flex-direction:column;gap:16px}}
.fila{{display:flex;gap:16px;align-items:flex-start}} .col{{display:flex;flex-direction:column;gap:16px}}
.card{{background:#ffffff08;border:1px solid #ffffff10;border-radius:12px;padding:10px 12px 12px}}
h2{{font-size:13px;font-weight:600;text-transform:uppercase;letter-spacing:1.6px;color:#7f889b;margin-bottom:8px;white-space:nowrap}}
h2 .src{{text-transform:none;letter-spacing:0;font:400 11px "DejaVu Sans Mono",monospace;color:#4f5669;margin-left:10px}}
h3{{font-size:11.5px;font-weight:500;color:#6c7486;margin:0 0 5px 2px}}
.row{{display:flex;gap:6px}} .subs{{display:flex;gap:18px}}
.tile{{position:relative;height:{TH}px;border-radius:10px;background:transparent;box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--c) 38%,transparent);padding:5px 9px;overflow:hidden}}
.tile .n{{font:700 23px "DejaVu Sans Mono",monospace;color:var(--c)}}
.tile .rg{{position:absolute;top:7px;right:9px;font:600 14px "DejaVu Sans",sans-serif;color:#d5dae3}}
.tile .rg.dis,.est b.dis{{color:#8a93a6}}
.tile .l{{display:block;font-size:12.5px;line-height:1.2;color:#c9ced8;margin-top:1px}}
.tile.larga{{background:linear-gradient(180deg,color-mix(in srgb,var(--c) 22%,#10131a),color-mix(in srgb,var(--c) 9%,#0d1016));box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--c) 40%,transparent),inset 0 1px 0 color-mix(in srgb,var(--c) 50%,transparent)}}
.tile.larga .l{{color:#e3e7ee}}
.tile .mm{{position:absolute;right:9px;bottom:6px;font:600 14px "DejaVu Sans",sans-serif;color:var(--c)}}
.tile.def{{box-shadow:inset 0 0 0 1px #ffffff14}} .tile.def .n{{color:#5a6172}} .tile.def .l,.tile.def .rg{{color:#5a6172}}
.mx{{border-spacing:6px 6px;margin:-6px}} .mx td{{padding:0}}
.mx th{{font-size:11.5px;font-weight:500;color:#6c7486;text-align:center;padding:0 2px}} .mx th.rl{{text-align:right;padding-right:4px}}
.mx th small{{display:block;font-size:10.5px;color:#5c6478}}
footer{{position:absolute;left:70px;right:70px;top:912px}}
.memo{{width:306px;border-color:{MEM}55}} .memo h2{{color:{MEM}}}
.memo .cu{{display:grid;grid-template-columns:1fr auto;gap:3px 12px;font-size:13px;color:#aab2c2}} .memo .cu b{{color:#eef1f6;font-family:"DejaVu Sans Mono",monospace}}
.memo .cu em{{font:700 13px "DejaVu Sans Mono",monospace;color:#eef1f6;font-style:normal;text-align:right}}
.memo .cu .t{{border-top:1px solid #ffffff22;padding-top:3px;color:#eef1f6}} .memo p{{font-size:11.5px;color:#7f889b;margin-top:6px}}
.linea{{display:flex;gap:30px;align-items:flex-start}} .ml{{width:200px;font-size:13px;color:#7f889b;padding-top:2px;flex:none}}
.mem{{position:relative;height:44px}}
.mem:before{{content:"";position:absolute;left:0;right:0;top:8px;height:2px;background:linear-gradient(90deg,#eef1f6,#eef1f633)}}
.dot{{position:absolute;top:0;transform:translateX(-50%);text-align:center}} .dot b{{display:block;width:18px;height:18px;border-radius:50%;background:#0b0d12;border:3px solid #eef1f6;margin:0 auto}}
.dot.rala b{{border-color:#8fae5d}} .dot span{{font:500 12.5px "DejaVu Sans Mono",monospace;color:#aab2c2}}
.leg{{display:flex;gap:14px;margin-top:22px;font-size:12.5px;color:#9aa3b5;align-items:center;white-space:nowrap}}
.lg i{{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}}
.est{{margin-left:auto;display:flex;gap:16px;align-items:center}} .est b{{color:#eef1f6;font-size:14px;margin-right:5px}}
.mini{{display:inline-block;width:22px;height:14px;border-radius:4px;margin-right:6px;vertical-align:-2px}}
.mini.larga{{background:linear-gradient(180deg,#8fae5d55,#8fae5d22);box-shadow:inset 0 0 0 1px #8fae5d88}}
</style>
<header><h1>Vector de observación</h1><span class="eq"><b>{n}</b>×<b>{len(SALTOS_DENSOS)}</b> + <b>{len(LARGA)}</b>×<b>{len(SALTOS_LEJANOS)}</b> = <b>{n * len(SALTOS_DENSOS) + len(LARGA) * len(SALTOS_LEJANOS)}</b></span></header>
{cards}
<footer>
<div class="linea"><div class="ml">memoria · ticks atrás</div>{linea_saltos()}</div>
<div class="leg">{leyenda}<span class="est"><span><i class="mini larga"></i>15×12</span><span><b>±</b>−1…+1</span><span><b>+1</b>0…1</span><span><b>−1</b>−1…0</span><span><b class="dis">◆</b>discreta</span><span><b>Δ</b>presente − pasada</span><span><b>↻</b>desde la pose</span></span></div>
</footer>"""


def render() -> None:
    v = leer_vector()
    malo = chequear(v)
    if malo:
        sys.exit("el dibujo mentiría:\n  " + "\n  ".join(malo))
    TMP.mkdir(exist_ok=True)
    HTML.write_text(armar_html(v), encoding="utf-8")
    chromium = binario_chromium()
    if not chromium:
        sys.exit("falta chromium")
    PNG.unlink(missing_ok=True)
    # Perfil descartable: nunca el perfil ni el puerto de depuración de la persona.
    with tempfile.TemporaryDirectory() as perfil:
        r = subprocess.run([str(chromium), "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                            f"--user-data-dir={perfil}", "--force-device-scale-factor=1", "--window-size=1920,1080",
                            f"--screenshot={PNG}", HTML.as_uri()], capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not PNG.exists():
        sys.exit(f"chromium falló ({r.returncode}):\n{r.stderr[-2000:]}")
    w, h = int.from_bytes(PNG.read_bytes()[16:20], "big"), int.from_bytes(PNG.read_bytes()[20:24], "big")
    if (w, h) != (1920, 1080):
        sys.exit(f"medida inesperada: {w}×{h}")
    print(f"render: {PNG} · {w}×{h}")


def binario_chromium() -> Path | None:
    # /usr/local/bin/chromium es un envoltorio que abre el perfil de la persona
    # con el puerto 9222: se salta.
    for nombre in ("chromium", "chromium-browser"):
        for carpeta in os.get_exec_path():
            ruta = Path(carpeta) / nombre
            if ruta.is_file() and os.access(ruta, os.X_OK) and b"--remote-debugging-port" not in ruta.read_bytes():
                return ruta
    return None


def monitor_vo() -> tuple[str, list[str]]:
    mons = json.loads(subprocess.run(["hyprctl", "monitors", "-j"], capture_output=True, text=True, check=True).stdout)
    nombres = [m["name"] for m in mons]
    for m in mons:
        if MONITOR_VO in m.get("description", ""):
            return m["name"], nombres
    sys.exit(f"no hay monitor con «{MONITOR_VO}» en la descripción: {nombres}")


def aplicar() -> None:
    if not PNG.exists():
        sys.exit("primero --render, y mirar la imagen")
    sello = time.strftime("%Y%m%d-%H%M%S")
    TMP.mkdir(exist_ok=True)
    shutil.copy2(HYPRPAPER, TMP / f"hyprpaper-{sello}.conf")
    if DESTINO.exists():
        shutil.copy2(DESTINO, TMP / f"{DESTINO.stem}-{sello}.png")
    shutil.copy2(PNG, DESTINO)
    salida, _ = monitor_vo()
    conf = HYPRPAPER.read_text(encoding="utf-8")
    bloques = re.findall(r"wallpaper\s*\{.*?\}", conf, re.S)
    viejo = next((b for b in bloques if re.search(rf"monitor\s*=\s*{re.escape(salida)}\s*\n", b)), None)
    nuevo = f"wallpaper {{\n    monitor  = {salida}\n    path     = {DESTINO}\n    fit_mode = cover\n}}"
    conf = conf.replace(viejo, nuevo) if viejo else conf.rstrip() + "\n\n" + nuevo + "\n"
    HYPRPAPER.write_text(conf, encoding="utf-8")
    print(f"respaldo: {TMP}/hyprpaper-{sello}.conf · {salida} ← {DESTINO}")
    # Nunca como hijo del agente: la unidad vive en session.slice.
    subprocess.run(["systemctl", "--user", "restart", "hyprpaper.service"], check=True)
    time.sleep(1.5)
    act = subprocess.run(["systemctl", "--user", "is-active", "hyprpaper.service"], capture_output=True, text=True)
    print(f"hyprpaper: {act.stdout.strip()}")
    if act.stdout.strip() != "active":
        sys.exit("hyprpaper no quedó activo: journalctl --user -u hyprpaper.service -n 20")


def main() -> None:
    args = sys.argv[1:]
    if "--render" in args:
        render()
    elif "--aplicar" in args:
        aplicar()
    else:
        v = leer_vector()
        malo = chequear(v)
        print(f"{v['tamano']} celdas · llenas en el Pelotero: {sorted(LLENA_PELOTERO)} · EN_DEFAULT: {sorted(v['en_default'])}")
        print("limpio" if not malo else "\n".join(malo))
        sys.exit(1 if malo else 0)


if __name__ == "__main__":
    main()
