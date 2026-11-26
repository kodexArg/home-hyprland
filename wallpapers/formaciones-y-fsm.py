# Formaciones y máquina de estados del soldado (fondo de pantalla, 1920×1080).
#
#   JUEGO=<repo del juego> PRESENTES=11 BANDA=330 ZOOM=1.1 RADIO=8 DISENO=formaciones-16.json python3 -I formaciones-y-fsm.py
#   chromium --headless --no-sandbox --hide-scrollbars --force-device-scale-factor=1 --window-size=1920,1080 \
#            --screenshot=formaciones-y-fsm-11.png file:///tmp/vo/formaciones-11.html
#
# La FSM sale de docs/fsm/ del juego (JUEGO; sin él, el checkout principal): nodos, clases, Rango Seguro y las
# aristas que se dibujan, que se verifican contra las tablas. Los textos de «Cuándo sale» y la leyenda son a mano
# (docs/wiki/fsm/reglas.md, tiempos.md y docs/wiki/soldado/chequeo.md). Con FILAS no hay FSM: son las filas de formaciones.
import html as escapar
import json
import math
import os
import re
import sys
from fractions import Fraction
from pathlib import Path

REPO = Path.home() / "Dev/SyV/juego-de-syv"  # solo el volcado de las formaciones
JUEGO = Path(globals().get("JUEGO") or os.environ.get("JUEGO") or Path.home() / "Dev/SyV/cadena-de-mando")  # de acá sale la FSM: docs/fsm/
VOLCADO = Path(globals().get("VOLCADO") or REPO / "skills/formaciones/formaciones.json")
DISENO = globals().get("DISENO") or os.environ.get("DISENO")
PRESENTES = int(globals().get("PRESENTES") or os.environ.get("PRESENTES") or 0)
FSM = globals().get("FSM")
SALIDA_DIR = Path("/tmp/vo")

ANCHO, ALTO = 1920, 1080
MARGEN_X, MARGEN_ARRIBA = 70, 32
HUECO = 18
PAD_CARD = 14
TEXTO_CARD = 92
MIN_CARD = 150
MIN_LEYENDA = 300
BANDA_FORMACIONES = int(os.environ.get("BANDA") or 455)
ZOOM_GRAFO = float(os.environ.get("ZOOM") or 1.2)
RADIO = float(os.environ.get("RADIO") or 10.5)
RADIO_NUCLEO = RADIO + 2.5
BORDE_M = 3.0
REGLA_M = 10
QUIETO_M = 2.0
CABEZA, PIE = 16, 18
FILA = ("marcha", "cuna", "caravana", "despliegue")

FONDO_CARD = "#141822"
TINTA, TINTA_2, TINTA_3 = "#eef1f6", "#aab2c2", "#7f889b"
NUCLEO = "#eef1f6"
GRUPOS = {
    "mando": ("#22a2b4", "cabos y oficial", (2, 3, 7)),
    "especialista": ("#d06a22", "especialistas", (5, 9)),
    "soldado": ("#9078d6", "soldados", (4, 6, 8, 10, 11)),
    "reserva": ("#6f7a8f", "reservistas", (12, 13, 14, 15, 16)),
}
FILAS = globals().get("FILAS") or os.environ.get("FILAS")
ORBITA = "#d06a22"
PARA = {
    "marcha": "llegar lejos rápido",
    "cuna": "avanzar sin saber qué hay",
    "despliegue": "combatir",
    "caravana": "plantarse en un punto",
    "descanso": "recuperar",
}

GRAFO_ANCHO, GRAFO_ALTO = 930, 386
NODO = (130, 44)
# Los nodos del grafo, en el plano del dibujo. Las cajas agrupan por clase
# (docs/fsm/_aristas.md del juego): una flecha entre cajas vale para todos sus nodos.
LUGAR = {
    "RETROCEDIENDO": (220, 76),
    "MARCHANDO": (80, 148),
    "CAMINANDO": (220, 148),
    "PATRULLANDO": (360, 148),
    "CORRIENDO": (220, 220),
    "OBSERVANDO": (545, 76),
    "ORDENANDO": (545, 182),
    "POSICIONANDO": (545, 232),
    "PERSIGUIENDO": (717, 76),
    "ALERTADO": (857, 76),
    "APUNTANDO": (717, 154),
    "HUYENDO": (717, 232),
    "DISPARADO": (857, 232),
    "DESCANSANDO": (330, 338),
    "DECIDIENDO": (130, 338),
}
# Dónde apoya la flecha en un nodo cuando llegan o salen varias: (dx, dy) desde su centro.
ANCLA = {
    ("OBSERVANDO", "PERSIGUIENDO"): (0, -10),
    ("OBSERVANDO", "APUNTANDO"): (0, 12),
    ("HUYENDO", "ALERTADO"): (40, 0),
    ("ALERTADO", "HUYENDO"): (0, 0),
    ("HUYENDO", "APUNTANDO"): (-24, 0),
    ("APUNTANDO", "HUYENDO"): (-24, 0),
}
# Las cajas de clase: nombre, (x, y, ancho, alto).
CAJAS = {
    "marcha": (8, 28, 426, 230),
    "vigilancia": (474, 28, 142, 80),
    "mando": (474, 128, 142, 140),
    "combate": (644, 28, 282, 242),
}
# Lo que reúne vigilancia y mando para las flechas que valen para los dos.
MARCO = (466, 20, 158, 258)
# Las clases que se dibujan sueltas (sin caja) y su tinte.
TINTE = {
    "descanso": "#eef1f6",
    "marcha": "#58a6e8",
    "vigilancia": "#6fbf73",
    "mando": "#d9a63a",
    "combate": "#e86a6a",
    "respaldo": "#9078d6",
    "final": "#7f889b",
}
FAMILIA = {
    "descanso": "descansa",
    "marcha": "marcha",
    "vigilancia": "vigila",
    "mando": "manda",
    "combate": "combate",
    "respaldo": "respaldo",
}
# El nombre corto de cada nodo, para la tarjeta. La verdad está en docs/fsm/.
CARTEL = {
    "DESCANSANDO": "recupera vigor",
    "CAMINANDO": "camina al destino",
    "CORRIENDO": "corre al destino",
    "MARCHANDO": "en formación",
    "RETROCEDIENDO": "se aleja mirando",
    "PATRULLANDO": "vuelta corta",
    "OBSERVANDO": "vigila quieto",
    "ORDENANDO": "grita la formación",
    "POSICIONANDO": "se encara",
    "ALERTADO": "vio a un enemigo",
    "APUNTANDO": "apunta al blanco",
    "DISPARADO": "acaba de tirar",
    "HUYENDO": "escapa del fuego",
    "PERSIGUIENDO": "va al último punto",
    "DECIDIENDO": "sin siguiente",
}
# Lo que se dibuja: (de, a, tipo, vuelve). tipo = cola | chequeo | mundo.
# `vuelve` es una flecha de ida y vuelta. Cada par se verifica contra docs/fsm/.
FLECHAS = [
    ("CAMINANDO", "CORRIENDO", "cola", True),
    ("CAMINANDO", "RETROCEDIENDO", "cola", True),
    ("CAMINANDO", "MARCHANDO", "cola", True),
    ("PATRULLANDO", "CAMINANDO", "cola", False),
    ("PATRULLANDO", "CORRIENDO", "cola", False),
    ("PATRULLANDO", "RETROCEDIENDO", "cola", False),
    ("MARCHANDO", "CORRIENDO", "cola", False),
    ("MARCHANDO", "RETROCEDIENDO", "cola", False),
    ("ALERTADO", "PERSIGUIENDO", "chequeo", False),
    ("ALERTADO", "APUNTANDO", "chequeo", False),
    ("ALERTADO", "HUYENDO", "chequeo", False),
    ("APUNTANDO", "HUYENDO", "mundo", False),
    ("APUNTANDO", "DISPARADO", "cola", True),
    ("APUNTANDO", "OBSERVANDO", "mundo", False),
    ("PERSIGUIENDO", "OBSERVANDO", "cola", False),
    ("HUYENDO", "POSICIONANDO", "cola", False),
]
# Los dos axiomas y el margen, de docs/wiki/fsm/tiempos.md y docs/wiki/soldado/chequeo.md del juego.
TIEMPOS = {"accion_minima_s": 2, "ventana_s": 1, "margen_orden": 0.2}
# «Cuándo sale»: lo que dicen los nodos de docs/fsm/ en corto. (nodos, clase del tinte, texto)
CUANDO = [
    (("CAMINANDO", "CORRIENDO", "MARCHANDO", "RETROCEDIENDO"), "marcha",
     "Llega al destino o cumple el plazo que sorteó la Iniciativa; antes lo cortan un bloqueo, un ping aceptado o el mundo. Al cerrar corre la cola, o cae a `DECIDIENDO` si está vacía."),
    (("PATRULLANDO",), "marcha",
     "Gasta 15 m, cumple su plazo o lo corta algo. Con la cola vacía y de vuelta en su sitio, sigue en `OBSERVANDO`."),
    (("OBSERVANDO",), "vigilancia",
     "Cumple el plazo que sorteó la Iniciativa, de 2 a 10 s. En calma y en su sitio, con la cola vacía, a veces patrulla (`PATRULLANDO`); la misma orden solo ajusta la mirada."),
    (("ORDENANDO",), "mando",
     "El núcleo grita la formación y espera a la tropa: de 5 a 10 s."),
    (("POSICIONANDO",), "mando",
     "Queda encarado o vence su tope de 1,9 s. No se decide: lo interpone la mecánica para girar, y después sigue la acción que esperaba en la cola."),
    (("DESCANSANDO",), "descanso",
     "No tiene plazo: sigue hasta que algo lo saca. Solo se llega desde la calma, y la red vuelve a decidir cada 1 s."),
    (("DECIDIENDO",), "respaldo",
     "El respaldo: la acción cerró con la cola vacía. La red decide en cada tick hasta dejar algo en la cola. Espera un estímulo hasta 5 s y sale con el primero; sin estímulo, observa. Nunca va a `DESCANSANDO`."),
    (("ALERTADO",), "combate",
     "Frena en el acto y grita el ping. La red elige: huir si lo atacan, apuntar, perseguir o retroceder."),
    (("APUNTANDO", "DISPARADO"), "combate",
     "Apunta hasta cumplir el tiempo de apunte y sale un solo tiro, que dura un tick. Pierde el blanco: observa. Otro enemigo lo apunta: huye."),
    (("HUYENDO", "PERSIGUIENDO"), "combate",
     "Huye hasta terminar la carrera y se da vuelta en `POSICIONANDO`. Persigue hasta el último punto del blanco. El combate sigue fuera de foco, sin tiempos."),
    (("MUERTO", "VIVO"), "final",
     "`MUERTO`: un impacto, para siempre. `VIVO`: la partida cerró."),
]


def grupo(p):
    for nombre, (_, _, puestos) in GRUPOS.items():
        if p in puestos:
            return nombre
    return "soldado"


def color(p, nucleo):
    return NUCLEO if p == nucleo else GRUPOS[grupo(p)][0]


def escuadra(f, todas, n):
    base = next(x for x in todas if x["clave"] == "cuna") if f["reposa"] else f
    return base["escuadras"][str(n)]


def lugares(esc):
    pos = {esc["nucleo"]: (0.0, 0.0, 0.0, False, esc["nucleo"])}
    for p, l in esc["lugares"].items():
        pos[int(p)] = (l["x"], l["y"], l["holgura"], l["orbita"], l["ancla"])
    return pos


def caja(esc):
    pos = lugares(esc).values()
    medio_x = max(max(abs(x) + h for x, _, h, _, _ in pos), BORDE_M) + BORDE_M
    arriba = max(y + h for _, y, h, _, _ in pos) + BORDE_M
    abajo = -min(y - h for _, y, h, _, _ in pos) + BORDE_M
    return medio_x, arriba, abajo


def escala(cajas):
    util_x = ANCHO - 2 * MARGEN_X

    def cabe(k):
        anchos = [max(MIN_CARD, 2 * cajas[c][0] * k + 2 * PAD_CARD) for c in FILA]
        if sum(anchos) + HUECO * len(FILA) + MIN_LEYENDA > util_x:
            return False
        return max(cajas[c][1] + cajas[c][2] for c in FILA) * k + CABEZA + PIE + TEXTO_CARD + 2 * PAD_CARD <= BANDA_FORMACIONES

    lo, hi = 1.0, 30.0
    for _ in range(40):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if cabe(k) else (lo, k)
    return lo


def soldado(cx, cy, p, nucleo, opacidad):
    if p == nucleo:
        return (f'<g opacity="{opacidad}"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{RADIO_NUCLEO + 5}" fill="{NUCLEO}" opacity=".14"/>'
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{RADIO_NUCLEO}" fill="{NUCLEO}" stroke="{FONDO_CARD}" stroke-width="1.5"/>'
                f'<text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle" class="num" fill="#0b0d12">{p}</text></g>')
    c = color(p, nucleo)
    return (f'<g opacity="{opacidad}"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{RADIO}" fill="{c}" stroke="{FONDO_CARD}" stroke-width="1.5"/>'
            f'<text x="{cx:.1f}" y="{cy + 3.6:.1f}" text-anchor="middle" class="num" fill="#0b0d12">{p}</text></g>')


def campo(esc, k, ancho, alto, arriba, reposa, con_regla=False):
    nucleo = esc["nucleo"]
    pos = lugares(esc)
    ox, oy = ancho / 2, arriba * k + CABEZA

    def px(x, y):
        return ox + x * k, oy - y * k

    capas = [f'<path d="M{ox - 8:.1f} 12 L{ox:.1f} 3 L{ox + 8:.1f} 12" fill="none" stroke="{TINTA_3}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>']
    opacidad = 0.4 if reposa else 1.0
    if not reposa:
        for r in sorted({round(math.hypot(x, y), 2) for x, y, _, orb, _ in pos.values() if orb}):
            capas.append(f'<circle cx="{ox:.1f}" cy="{oy:.1f}" r="{r * k:.1f}" fill="none" stroke="{ORBITA}" stroke-opacity=".16" stroke-width="{2 * QUIETO_M * k:.1f}"/>'
                         f'<circle cx="{ox:.1f}" cy="{oy:.1f}" r="{r * k:.1f}" fill="none" stroke="{ORBITA}" stroke-width="1.6" stroke-dasharray="4 4"/>')
        for p, (x, y, h, _, _) in pos.items():
            if h > 0 and p == 3:
                cx, cy = px(x, y)
                capas.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{h * k:.1f}" fill="{ORBITA}" fill-opacity=".08" stroke="{ORBITA}" stroke-width="1.6" stroke-dasharray="4 4"/>')
            elif h > 0:
                cx, cy = px(x, y)
                capas.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{h * k:.1f}" fill="{color(p, nucleo)}" fill-opacity=".13" stroke="{color(p, nucleo)}" stroke-opacity=".35" stroke-width="1.5"/>')
        for p, (x, y, _, orb, ancla) in pos.items():
            if p != nucleo and ancla != nucleo and not orb:
                a, b = px(x, y), px(*pos[ancla][:2])
                capas.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{color(p, nucleo)}" stroke-width="1.6" stroke-dasharray="4 3"/>')
    for p in sorted(pos, reverse=True):
        capas.append(soldado(*px(*pos[p][:2]), p, nucleo, opacidad))
    regla = REGLA_M * k
    if con_regla:
        capas.append(f'<g stroke="{TINTA_3}" stroke-width="1.6"><line x1="4" y1="{alto - 7}" x2="{4 + regla:.1f}" y2="{alto - 7}"/>'
                 f'<line x1="4" y1="{alto - 12}" x2="4" y2="{alto - 2}"/><line x1="{4 + regla:.1f}" y1="{alto - 12}" x2="{4 + regla:.1f}" y2="{alto - 2}"/></g>'
                 f'<text x="{9 + regla:.1f}" y="{alto - 3}" class="regla">{REGLA_M} m</text>')
    return f'<svg width="{ancho:.0f}" height="{alto:.0f}" viewBox="0 0 {ancho:.0f} {alto:.0f}">{"".join(capas)}</svg>'


def leyenda(presentes):
    filas = [f'<div class="li"><svg width="36" height="36"><circle cx="18" cy="18" r="{RADIO_NUCLEO + 5}" fill="{NUCLEO}" opacity=".14"/><circle cx="18" cy="18" r="{RADIO_NUCLEO}" fill="{NUCLEO}"/></svg><span><b>núcleo</b> · el sargento</span></div>']
    for c, texto, puestos in GRUPOS.values():
        puestos = [p for p in puestos if p in presentes]
        if not puestos:
            continue
        filas.append(f'<div class="li"><svg width="36" height="36"><circle cx="18" cy="18" r="{RADIO}" fill="{c}"/></svg><span><b>{texto}</b> · {f"{puestos[0]} a {puestos[-1]}" if len(puestos) > 3 and puestos[-1] - puestos[0] == len(puestos) - 1 else " ".join(map(str, puestos))}</span></div>')
    filas.append(f'<div class="li"><svg width="36" height="36"><line x1="3" y1="18" x2="33" y2="18" stroke="{TINTA_2}" stroke-width="1.6" stroke-dasharray="4 3"/></svg><span>cuelga de su cabo</span></div>')
    filas.append(f'<div class="li"><svg width="36" height="36"><circle cx="18" cy="18" r="13" fill="none" stroke="{ORBITA}" stroke-width="1.6" stroke-dasharray="4 4"/></svg><span>órbita del apuntador</span></div>')
    filas.append(f'<div class="li"><svg width="36" height="36"><circle cx="18" cy="18" r="13" fill="{GRUPOS["soldado"][0]}" fill-opacity=".13" stroke="{GRUPOS["soldado"][0]}" stroke-opacity=".35" stroke-width="1.5"/><circle cx="18" cy="18" r="{RADIO}" fill="{GRUPOS["soldado"][0]}"/></svg><span>libertad de su lugar</span></div>')
    return f'<section class="card ley"><h2>Quién es quién</h2>{"".join(filas)}</section>'


def disenar(datos, n, ruta=None):
    diseno = json.loads(Path(ruta or DISENO).read_text(encoding="utf-8"))
    for f in datos["formaciones"]:
        puestos = diseno["lugares"].get(f["clave"])
        if puestos is None:
            continue
        libertad = diseno["libertad"][f["clave"]]
        f["escuadras"][str(n)] = {"nucleo": 1, "lugares": {
            p: {"x": x, "y": y, "holgura": float(libertad.get(p, 0)),
                "orbita": False, "ancla": 3 if p == "5" else 1}
            for p, (x, y) in puestos.items()}}


def formaciones(n=None, diseno=None, titulo=None, con_leyenda=True):
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    n = n or PRESENTES or datos["por_defecto"]
    if diseno or DISENO:
        disenar(datos, n, diseno)
    todas = {f["clave"]: f for f in datos["formaciones"]}
    escs = {c: escuadra(f, datos["formaciones"], n) for c, f in todas.items()}
    cajas = {c: caja(e) for c, e in escs.items()}
    k = escala(cajas)
    alto_m = max(cajas[c][1] + cajas[c][2] for c in FILA)
    arriba_m = max(cajas[c][1] for c in FILA)
    cards = []
    for c in FILA:
        f = todas[c]
        ancho = max(MIN_CARD - 2 * PAD_CARD, 2 * cajas[c][0] * k)
        svg = campo(escs[c], k, ancho, alto_m * k + CABEZA + PIE, arriba_m, f["reposa"], False)
        cards.append(f'<section class="card"><div class="campo">{svg}</div><h3>{f["nombre"]}</h3><p>{PARA[c]}</p></section>')
    if con_leyenda:
        cards.append(leyenda(set(lugares(escs["cuna"]))))
    cabecera = f'<header><h1>{titulo or "Formaciones"}</h1>' + ('' if titulo else f'<span class="eq"><b>{n}</b></span>') + '</header>'
    return cabecera + f'<div class="fila" style="height:{BANDA_FORMACIONES}px">{"".join(cards)}</div>'


def numero(x):
    return f"{x:g}".replace(".", ",")


def rango(texto):
    """El Rango Seguro de la tabla de campos, en corto: «2 a 15 s (2 a 20 m)» → «2–15 s»."""
    if m := re.match(r"(\d+(?:,\d+)?) a (\d+(?:,\d+)?) s", texto):
        return f"{m.group(1)}–{m.group(2)} s"
    if m := re.match(r"Fijo: (\d+(?:,\d+)?) s", texto):
        return f"{m.group(1)} s"
    if m := re.match(r"(\d+(?:,\d+)?) s en adelante", texto):
        return f"{m.group(1)} s +"
    return ""


def esquema():
    """La FSM de hoy: los nodos y las aristas salen de docs/fsm/ del juego, no se escriben a mano."""
    if FSM:
        return FSM
    carpeta = JUEGO / "docs/fsm"
    estados, aristas = [], []
    for ruta in sorted(carpeta.glob("[A-Z]*.md")):
        texto = ruta.read_text(encoding="utf-8")
        clase = re.search(r"^\| Clase \| (.+?) \|", texto, re.M)
        if not clase:
            sys.exit(f"{ruta.name}: no tiene la fila Clase")
        rs = re.search(r"^\| Rango Seguro \| (.+?) \|", texto, re.M)
        estados.append({"id": ruta.stem, "clase": clase.group(1), "rango": rango(rs.group(1)) if rs else ""})
        for m in re.finditer(r"^\| \d+ \| \[`([A-Z]+)`\]\([^)]*\) \| (\w+) \|", texto, re.M):
            aristas.append({"de": ruta.stem, "a": m.group(1), "disparador": m.group(2)})
    if not estados:
        sys.exit(f"no hay nodos en {carpeta} (JUEGO={JUEGO})")
    return {"estados": estados, "aristas": aristas}


def verificar(estados, aristas):
    """El dibujo no puede mentir: cada flecha y cada lugar tienen que existir en docs/fsm/."""
    ids = {e["id"] for e in estados}
    hay = {(a["de"], a["a"]) for a in aristas}
    malo = [f"{x} no tiene lugar" for x in ids - set(LUGAR) if next(e for e in estados if e["id"] == x)["clase"] != "final"]
    malo += [f"{x} tiene lugar y no es un nodo" for x in set(LUGAR) - ids]
    malo += [f"{x} no tiene cartel" for x in set(LUGAR) - set(CARTEL)]
    malo += [f"{x} sin tinte: {e['clase']}" for e in estados for x in [e["id"]] if e["clase"] not in TINTE]
    malo += [f"{de} → {a} no está en docs/fsm/" for de, a, _, _ in FLECHAS if (de, a) not in hay]
    malo += [f"{a} → {de} no está en docs/fsm/" for de, a, _, vuelve in FLECHAS if vuelve and (a, de) not in hay]
    por_clase = {e["id"]: e["clase"] for e in estados}
    for ca, cb in (("marcha", "vigilancia"), ("marcha", "mando"), ("vigilancia", "mando"), ("vigilancia", "marcha"), ("mando", "marcha"), ("mando", "vigilancia")):
        if not any(por_clase.get(de) == ca and por_clase.get(a) == cb for de, a in hay):
            malo.append(f"ninguna arista de {ca} a {cb}")
    for clase in ("marcha", "vigilancia", "mando"):
        if not any(por_clase.get(de) == clase and a == "DESCANSANDO" for de, a in hay):
            malo.append(f"ninguna arista de {clase} a DESCANSANDO")
        if not any(de == "DESCANSANDO" and por_clase.get(a) == clase for de, a in hay):
            malo.append(f"ninguna arista de DESCANSANDO a {clase}")
    if any(a == "DESCANSANDO" and por_clase.get(de) in ("combate", "respaldo") for de, a in hay):
        malo.append("hay una arista del combate o del respaldo a DESCANSANDO")
    if malo:
        sys.exit("el dibujo mentiría:\n  " + "\n  ".join(malo))


def ancla(estado, otro):
    x, y = LUGAR[estado]
    dx, dy = ANCLA.get((estado, otro), (0, 0))
    return x + dx, y + dy


def recorte(estado, otro, margen):
    w, h = NODO
    cx, cy = LUGAR[estado]
    ax, ay = ancla(estado, otro)
    bx, by = ancla(otro, estado)
    dx, dy = bx - ax, by - ay
    tx = ((cx + math.copysign(w / 2 + margen, dx) - ax) / dx) if dx else math.inf
    ty = ((cy + math.copysign(h / 2 + margen, dy) - ay) / dy) if dy else math.inf
    t = min(tx, ty)
    return ax + dx * t, ay + dy * t


def nodo(e):
    x, y = LUGAR[e["id"]]
    w, h = NODO
    rg = f'<span class="rg">{e["rango"]}</span>' if e["rango"] else ""
    clase = "nodo resp" if e["clase"] == "respaldo" else "nodo"
    return (f'<div class="{clase}" data-estado="{e["id"]}" style="--c:{TINTE[e["clase"]]};left:{x - w / 2:.0f}px;top:{y - h / 2:.0f}px;width:{w}px;height:{h}px">'
            f'<span class="nm">{e["id"]}</span><span class="ct">{CARTEL[e["id"]]}</span>{rg}</div>')


def flechas(estados):
    por_clase = {e["id"]: e["clase"] for e in estados}
    tonos = {"cola": "#7d93b4", "combate": TINTE["combate"], "respaldo": TINTE["respaldo"]}
    puntas = "".join(
        f'<marker id="p-{n}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse" markerUnits="userSpaceOnUse"><path d="M0 1.2 L10 5 L0 8.8 z" fill="{c}"/></marker>'
        for n, c in tonos.items()
    )
    capas = [f"<defs>{puntas}</defs>"]
    # las cajas de clase, al fondo
    x, y, w, h = MARCO
    capas.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="none" stroke="#ffffff" stroke-opacity=".10"/>')
    for clase, (x, y, w, h) in CAJAS.items():
        c = TINTE[clase]
        capas.append(f'<rect class="caja" data-clase="{clase}" x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{c}" fill-opacity=".045" stroke="{c}" stroke-opacity=".38" stroke-dasharray="5 5"/>'
                     f'<text x="{x + 11}" y="{y + 16}" class="caja-t" fill="{c}">{clase.upper()}</text>')
    # flechas entre cajas: valen para todos los nodos de las dos cajas
    cola = f'stroke="{tonos["cola"]}" stroke-width="2" marker-start="url(#p-cola)" marker-end="url(#p-cola)"'
    capas.append(f'<line data-entre="marcha vigilancia mando" x1="438" y1="118" x2="462" y2="118" {cola}/>')
    capas.append(f'<line data-entre="vigilancia mando" x1="545" y1="112" x2="545" y2="124" {cola}/>')
    capas.append(f'<line data-entre="marcha DESCANSANDO" x1="300" y1="262" x2="300" y2="310" {cola}/>')
    capas.append(f'<line data-entre="vigilancia mando DESCANSANDO" x1="392" y1="322" x2="496" y2="282" {cola}/>')
    # el respaldo: cae desde cualquier acción con la cola vacía y sale a casi cualquiera
    resp = f'stroke="{tonos["respaldo"]}" stroke-width="1.6" stroke-dasharray="5 4" marker-start="url(#p-respaldo)" marker-end="url(#p-respaldo)" fill="none"'
    capas.append(f'<line data-entre="marcha DECIDIENDO" x1="130" y1="262" x2="130" y2="310" {resp}/>')
    capas.append(f'<path data-entre="vigilancia mando DECIDIENDO" d="M130 362 V380 H545 V282" {resp}/>')
    # flechas entre nodos
    for de, a, tipo, vuelve in FLECHAS:
        familia = "combate" if por_clase[de] == "combate" else "cola"
        p, q = recorte(de, a, 3), recorte(a, de, 3)
        ancho = {"cola": 1.6, "chequeo": 2.2, "mundo": 3.2}[tipo]
        trazo = ' stroke-dasharray="1.5 4" stroke-linecap="round"' if tipo == "chequeo" else ""
        inicio = f' marker-start="url(#p-{familia})"' if vuelve else ""
        capas.append(f'<line data-de="{de}" data-a="{a}" data-tipo="{tipo}" x1="{p[0]:.1f}" y1="{p[1]:.1f}" x2="{q[0]:.1f}" y2="{q[1]:.1f}" stroke="{tonos[familia]}" stroke-width="{ancho}"{trazo} stroke-opacity=".9"{inicio} marker-end="url(#p-{familia})"/>')
    # ALERTADO retrocede: la larga, por arriba de todo
    ax, ay = LUGAR["ALERTADO"]
    rx, ry = LUGAR["RETROCEDIENDO"]
    capas.append(f'<path data-de="ALERTADO" data-a="RETROCEDIENDO" data-tipo="chequeo" d="M{ax} {ay - NODO[1] / 2 - 3} V9 H{rx} V{ry - NODO[1] / 2 - 4}" fill="none" stroke="{tonos["combate"]}" stroke-width="2.2" stroke-dasharray="1.5 4" stroke-linecap="round" stroke-opacity=".9" marker-end="url(#p-combate)"/>')
    return f'<svg class="hilos" width="{GRAFO_ANCHO}" height="{GRAFO_ALTO}" viewBox="0 0 {GRAFO_ANCHO} {GRAFO_ALTO}">{"".join(capas)}</svg>'


def trazo(tipo):
    ancho, extra = {"cola": (1.6, ""), "chequeo": (2.2, ' stroke-dasharray="1.5 4" stroke-linecap="round"'), "mundo": (3.2, "")}[tipo]
    return f'<svg width="30" height="10" viewBox="0 0 30 10"><line x1="1" y1="5" x2="29" y2="5" stroke="#9aa3b5" stroke-width="{ancho}"{extra}/></svg>'


def pie_del_grafo(estados):
    por_id = {e["id"]: e for e in estados}
    fichas = "".join(
        f'<span class="ficha" data-estado="{e}" style="--c:{TINTE["final"]}"><b>{e}</b> {texto}</span>'
        for e, texto in (("MUERTO", "por impacto o explosión"), ("VIVO", "en pie al cerrar la partida"))
        if e in por_id
    )
    familias = "".join(f'<span><i class="cu" style="background:{TINTE[g]}"></i>{t}</span>' for g, t in FAMILIA.items())
    return (f'<div class="pie"><div class="ln"><span class="tt">todo nodo vivo →</span>{fichas}'
            f'<span><i class="al fijo"></i>ver a un enemigo abre <b>ALERTADO</b></span></div>'
            f'<div class="ln">{familias}<span><b class="mono">2–15 s</b> Rango Seguro: entre cuánto sortea el plazo la Iniciativa</span></div>'
            f'<div class="ln"><span>{trazo("cola")} la cola o la mecánica</span><span>{trazo("chequeo")} un chequeo</span><span>{trazo("mundo")} algo del mundo</span>'
            f'<span>caja → caja: vale para todos sus nodos</span><span class="resp">┄ <b>DECIDIENDO</b>: el respaldo, cae con la cola vacía</span></div>'
            f'<div class="ln tenue">ninguna acción decidida dura menos de {numero(TIEMPOS["accion_minima_s"])} s · la siguiente se decide {numero(TIEMPOS["ventana_s"])} s antes, en un chequeo: '
            f'plazo, llegada, ping, bloqueo o alerta · cambiar de idea cuesta {numero(TIEMPOS["margen_orden"])} · casi todo nodo puede dejarse a sí mismo en la cola</div></div>')


def prosa(texto):
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", escapar.escape(texto))


def cuando():
    filas = "".join(
        f'<p><span class="qs">{" · ".join(f"""<b data-estado="{n}" style="color:{TINTE[clase]}">{n}</b>""" for n in nodos)}</span>'
        f'<span class="tx">{prosa(texto)}</span></p>'
        for nodos, clase, texto in CUANDO
    )
    return f'<section class="card cuando"><h2>Cuándo sale</h2><div class="lista">{filas}</div></section>'


def fsm():
    datos = esquema()
    estados, aristas = datos["estados"], datos["aristas"]
    verificar(estados, aristas)
    cabecera = (f'<header class="dos"><h1>Máquina de estados</h1><span class="eq"><b>{len(estados)}</b> nodos · <b>{len(aristas)}</b> aristas · un tránsito por tick · '
                f'ninguna acción decidida dura menos de <b>{numero(TIEMPOS["accion_minima_s"])} s</b></span></header>')
    nodos = "".join(nodo(e) for e in estados if e["id"] in LUGAR)
    grafo = f'<div class="grafo">{flechas(estados)}{nodos}</div>'
    return cabecera + f'<div class="fsm"><div class="izq" style="width:{GRAFO_ANCHO * ZOOM_GRAFO:.0f}px">{grafo}{pie_del_grafo(estados)}</div>{cuando()}</div>'


def cuerpo():
    if not FILAS:
        return formaciones() + fsm()
    global BANDA_FORMACIONES, RADIO, RADIO_NUCLEO
    filas, presentes = [], set()
    for parte in FILAS.split(";"):
        n, ruta, titulo, banda, radio = parte.split(":")
        BANDA_FORMACIONES, RADIO = int(banda), float(radio)
        RADIO_NUCLEO = RADIO + 2.5
        filas.append(formaciones(int(n), ruta, titulo, False))
        presentes |= {1, *map(int, json.loads(Path(ruta).read_text(encoding="utf-8"))["lugares"]["cuna"])}
    return f'<div class="pagina"><div class="filas">{"".join(filas)}</div>{leyenda(presentes)}</div>'


def main():
    mono = '"JetBrains Mono","DejaVu Sans Mono",monospace'
    html = f'''<!doctype html><meta charset=utf-8><style>
*{{box-sizing:border-box;margin:0}}
body{{width:{ANCHO}px;height:{ALTO}px;background:radial-gradient(ellipse at 70% 20%,#161b26,#0b0d12 70%);color:#c9ced8;font-family:"Inter","IBM Plex Sans","DejaVu Sans",sans-serif;padding:{MARGEN_ARRIBA}px {MARGEN_X}px 0;overflow:hidden}}
header{{display:flex;align-items:baseline;gap:24px;margin-bottom:10px}} header.dos{{margin-top:8px;margin-bottom:8px}}
h1{{font-size:25px;font-weight:600;color:{TINTA};letter-spacing:.5px}}
.eq{{font:500 17px {mono};color:#8a93a6}} .eq b{{color:{TINTA}}}
.fila{{display:flex;gap:{HUECO}px;align-items:stretch;height:{BANDA_FORMACIONES}px}}
.card{{background:#ffffff08;border:1px solid #ffffff10;border-radius:12px;padding:{PAD_CARD}px}}
.fila .card{{display:flex;flex-direction:column;align-items:center}}
.campo{{flex:1;display:flex;align-items:center}} .campo svg{{display:block;overflow:visible}}
h3{{font-size:25px;font-weight:700;color:{TINTA};letter-spacing:2.5px;margin-top:8px;line-height:1.15}}
.fila p{{font-size:14.5px;color:{TINTA_2};margin-top:2px;white-space:nowrap}}
.num{{font:700 10.5px {mono}}}
.regla{{font:500 12px {mono};fill:{TINTA_3}}}
.fila .ley{{flex:1;align-items:flex-start;justify-content:center;gap:5px;padding-left:26px}}
h2{{font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:1.5px;color:{TINTA_3};margin-bottom:8px}}
.fila .li{{margin:-3px 0}} .li{{display:flex;align-items:center;gap:10px;font-size:15.5px;color:{TINTA_2}}} .li svg{{flex:none}} .li b{{color:{TINTA};font-weight:600}}
.mono{{font-family:{mono}}}
.fsm{{display:flex;gap:{HUECO}px;align-items:flex-start}}
.grafo{{position:relative;flex:none;width:{GRAFO_ANCHO}px}}
.hilos{{display:block}}
.nodo{{position:absolute;border-radius:8px;background:color-mix(in srgb,var(--c) 15%,#10131a);border:1px solid color-mix(in srgb,var(--c) 38%,#10131a);border-left:4px solid var(--c);padding:5px 7px 0 8px}}
.nodo .nm{{display:block;font:700 12.5px {mono};color:var(--c);letter-spacing:.2px}}
.nodo .rg{{position:absolute;right:8px;top:-8px;font:700 9.5px {mono};color:#0b0d12;background:var(--c);border-radius:4px;padding:1px 5px;letter-spacing:.3px}}
.nodo .ct{{font-size:12px;color:#d5dae3}}
.nodo.resp{{border-style:dashed;border-left-style:solid}}
.caja-t{{font:700 10.5px {mono};letter-spacing:1.6px}}
.al{{border-radius:50%;background:{TINTE["combate"]}}}
.al.fijo{{display:inline-block;width:9px;height:9px;margin-right:6px}}
.ln svg{{flex:none;margin-right:7px;vertical-align:middle}} .ln .resp{{color:{TINTE["respaldo"]}}} .ln .resp b{{color:{TINTE["respaldo"]}}}
.pie{{margin-top:2px;font-size:12.5px;color:{TINTA_2}}} .pie b{{color:{TINTA};font-weight:600}}
.ln{{display:flex;flex-wrap:wrap;align-items:center;gap:2px 16px;margin-top:6px}} .ln.tenue{{color:{TINTA_3};font-size:12px}}
.tt{{color:{TINTA_3}}}
.ficha{{border-radius:6px;background:color-mix(in srgb,var(--c) 15%,#10131a);border-left:4px solid var(--c);padding:3px 9px 3px 7px}} .ficha b{{font:700 12px {mono};color:#c2c8d4;margin-right:4px}}
.cu{{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px}}
.fsm>.card.cuando{{flex:1;min-width:0;align-self:stretch;padding:16px 20px 12px}}
.card.cuando h2{{margin-bottom:12px}}
.card.cuando .lista{{columns:2;column-gap:26px}}
.card.cuando p{{break-inside:avoid;display:flex;flex-direction:column;gap:2px;margin:0 0 9px}}
.card.cuando .qs{{font:700 12.5px {mono};letter-spacing:.2px;line-height:1.25}}
.card.cuando .tx{{font-size:14px;line-height:1.34;color:#c5ccd8}}
.fila .card{{flex:1}} .fila .ley{{flex:1.15}} .puntos.abajo{{justify-content:center;margin:14px 0 0}} .num{{font-size:12px}} .fila h3{{font-size:22px;letter-spacing:4px;font-weight:600}} .fila p{{font-size:13.5px;color:{TINTA_3}}}
header .eq b{{font-weight:500;color:{TINTA_3}}} header h1{{font-weight:500;letter-spacing:1px}}
.puntos{{margin-left:auto;display:flex;gap:22px;font:500 14px {mono};color:{TINTA_3}}} .puntos i{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px}}
.fsm{{justify-content:center;margin-top:16px}} .izq{{flex:none}} .grafo{{zoom:{ZOOM_GRAFO}}}
.nodo{{border-radius:10px}}
.pagina{{display:flex;gap:{HUECO}px;align-items:stretch}} .filas{{flex:1;min-width:0}} .filas header{{margin-top:6px}}
.pagina>.ley{{flex:none;width:{MIN_LEYENDA - HUECO}px;margin-top:46px;margin-bottom:0;display:flex;flex-direction:column;justify-content:center;gap:9px;padding-left:28px}}
code{{font:600 13.5px {mono};color:{TINTA}}}
</style>
{cuerpo()}'''
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    nombre = "filas" if FILAS else PRESENTES or datos['por_defecto']
    salida = SALIDA_DIR / f"formaciones-{nombre}.html"
    os.makedirs(SALIDA_DIR, exist_ok=True)
    salida.write_text(html, encoding="utf-8")
    print(salida)


main()
