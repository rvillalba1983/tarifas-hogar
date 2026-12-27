#!/usr/bin/env python3
"""Calcula costes y genera index.html. Con --probar solo comprueba los datos."""
import json, sys
from datetime import date
from html import escape
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
IVA, IEE = 1.21, 1.0511269632
BONO_SOCIAL, CONTADOR = 0.024688 * 365, 0.81 * 12
HIDROCARBUROS = 0.00234
REPARTO = (0.25, 0.26, 0.49)  # punta, llano, valle
DIAS_MAX = 20  # antigüedad máxima de una comprobación
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def media(primero, despues, meses):
    """Media de dos años cuando el precio cambia tras una promoción."""
    return primero if despues is None else (primero * meses + despues * (24 - meses)) / 24


def coste(cat, p, o):
    """Euros al año, con impuestos, de media en los dos primeros años."""
    if cat == "luz":
        def un_anio(energia):
            consumo = p["kwh"] * sum(r * e for r, e in zip(REPARTO, energia))
            fijo = p["kw"] * 365 * sum(o["potencia"])
            return ((consumo + fijo + BONO_SOCIAL) * IEE + CONTADOR) * IVA
        d = o.get("energia_despues")
        return media(un_anio(o["energia"]), un_anio(d) if d else None, o.get("meses"))
    if cat == "gas":
        t = p["tramo"]
        def un_anio(kwh):
            return (o["fijo"][t] * 12 + p["kwh"] * (kwh[t] + HIDROCARBUROS)) * IVA
        d = o.get("kwh_despues")
        return media(un_anio(o["kwh"]), un_anio(d) if d else None, o.get("meses"))
    if cat == "seguro":
        return o["anual"]
    if cat == "banco":
        return o["comision"] - sum(p["saldo"] * tae / 100 * m / 12 for tae, m in o["intereses"]) / 2
    return 12 * media(o["precio"], o.get("precio_despues"), o.get("meses"))


def encaja(p, o):
    if "perfiles" in o:
        return p["id"] in o["perfiles"]
    return o.get("min_kwh", 0) <= p.get("kwh", 0) <= o.get("max_kwh", 10**9)


def fecha(d, anio=True):
    d = date.fromisoformat(d)
    return f"{d.day} de {MESES[d.month - 1]}" + (f" de {d.year}" if anio else "")


def proxima(hoy):
    for dia in (2, 17):
        if hoy.day < dia:
            return hoy.replace(day=dia)
    return date(hoy.year + hoy.month // 12, hoy.month % 12 + 1, 2)


def num(x, dec=0):
    s = f"{abs(x):,.{dec}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return s + " €"


def precio(cat, c):
    """Texto del coste en la unidad en que se paga cada cosa."""
    if cat == "banco":
        return f"Ganas {num(c)} al año" if round(c) < 0 else f"{num(c)} al año"
    return f"{num(c)} al año" if cat == "seguro" else f"{num(c / 12, 2)} al mes"


def calcular(datos):
    revisado = date.fromisoformat(datos["revisado"])
    res = {}
    for cat in datos["categorias"]:
        ids = [o["id"] for o in cat["ofertas"]]
        assert len(ids) == len(set(ids)), f"{cat['id']}: id repetido"
        for o in cat["ofertas"]:
            quien = f"{cat['id']}/{o['id']}"
            dias = (revisado - date.fromisoformat(o["comprobado"])).days
            assert 0 <= dias <= DIAS_MAX, f"{quien}: comprobado hace {dias} días"
            assert o["fuente"].startswith("https://") and o["web"].startswith("https://"), quien
            assert not o.get("hasta") or date.fromisoformat(o["hasta"]) >= revisado, f"{quien}: caducada"
            despues = any(k in o for k in ("precio_despues", "energia_despues", "kwh_despues"))
            assert despues == ("meses" in o), f"{quien}: falta meses o el precio de después"
            if cat["id"] == "luz":
                assert all(0.03 < e < 0.5 for e in o["energia"]) and all(0 <= x < 0.3 for x in o["potencia"]), quien
            if cat["id"] in ("movil", "internet"):
                assert 1 <= o["precio"] <= 150, quien
        for p in cat["perfiles"]:
            filas = sorted(((coste(cat["id"], p, o), o) for o in cat["ofertas"] if encaja(p, o)), key=lambda f: f[0])
            assert len(filas) >= 3, f"{cat['id']}/{p['id']}: menos de 3 tarifas"
            mejor = next(f for f in filas if not f[1].get("zona") and not f[1].get("variable"))
            habitual = next((f for f in filas if f[1]["id"] == p["habitual"]), None)
            assert habitual and habitual[0] >= mejor[0], f"{cat['id']}/{p['id']}: revisa «habitual»"
            zona = next((f for f in filas if f[1].get("zona") and f[0] < mejor[0]), None)
            res[p["id"]] = dict(filas=filas, mejor=mejor, habitual=habitual, zona=zona)
    return res


def nombre(o):
    return escape(f"{o['tarifa']} de {o['compania']}" if o["compania"] != "Mercado regulado" else o["tarifa"])


def icono(nombre_):
    return f'<svg class="icono" aria-hidden="true"><use href="#i-{nombre_}"/></svg>'


def enlace(o, texto, clase=""):
    return f'<a{f" class={chr(34)}{clase}{chr(34)}" if clase else ""} href="{escape(o["web"])}" rel="noopener">{texto}<span class="oculto"> de {nombre(o)}</span></a>'


def tarjeta(o, cuanto, nivel, elegida=False, extra="", marcas=""):
    """Una tarifa de la lista."""
    marca = '<span class="marca elegida">Propuesta</span>' if elegida else ""
    hasta = f" Precio anunciado hasta el {fecha(o['hasta'])}." if o.get("hasta") else ""
    fuente = f' <a href="{escape(o["fuente"])}" rel="noopener">Fuente del precio<span class="oculto"> de {nombre(o)}</span></a>' if o["fuente"] != o["web"] else ""
    return f"""<li>
<h{nivel}>{escape(o["compania"])} <span>{escape(o["tarifa"])}</span></h{nivel}>
<p class="cuanto">{cuanto}</p>
{f'<p class="marcas">{marca}{marcas}</p>' if marca or marcas else ""}{extra}<p class="nota">{escape(o["nota"])}{hasta}</p>
<p class="enlaces">{enlace(o, "Ver tarifa")}{fuente}</p>
</li>
"""


def lista(filas):
    """Las cinco primeras a la vista y el resto plegado."""
    if len(filas) <= 6:
        return f'<ol class="lista">\n{"".join(filas)}</ol>'
    return f"""<ol class="lista">
{"".join(filas[:5])}</ol>
<details><summary>Ver {len(filas) - 5} más</summary>
<ol class="lista" start="6">
{"".join(filas[5:])}</ol></details>"""


def barras(ahora, propuesta, cat):
    tope = max(ahora, propuesta, 1)
    return "".join(
        f'<div class="barra {clase}"><p>{texto} <strong>{precio(cat, c)}</strong></p><div aria-hidden="true"><i style="width:{max(c, 0) / tope * 100:.0f}%"></i></div></div>'
        for clase, texto, c in (("ahora", "Lo que tienes", ahora), ("mejor", "La propuesta", propuesta)))


def panel(cat, p, r):
    c = cat["id"]
    m, h = r["mejor"], r["habitual"]
    opciones = "".join(
        f'<option value="{coste_:.2f}" data-id="{o["id"]}"{" selected" if o["id"] == p["habitual"] else ""}>{escape(o["compania"])}: {escape(o["tarifa"])}</option>'
        for coste_, o in sorted(r["filas"], key=lambda f: f[1]["compania"].lower()))
    unidad = "año" if c in ("seguro", "banco") else "mes"
    filas = []
    for coste_, o in r["filas"]:
        marcas = ('<span class="marca">Según zona</span>' if o.get("zona") else "") + ('<span class="marca">Precio variable</span>' if o.get("variable") else "")
        filas.append(tarjeta(o, precio(c, coste_), 3, o["id"] == m[1]["id"], marcas=marcas))
    zona = ""
    if r["zona"]:
        zo = r["zona"]
        zona = f'<p class="zona">Si tienes cobertura, {nombre(zo[1])} sale aún mejor: {precio(c, zo[0])}.</p>'
    if m[1]["id"] == h[1]["id"]:
        titular, detalle = "No cambies", "Ya tienes la más barata con un servicio parecido."
    else:
        titular, detalle = f"Ahorras {num(h[0] - m[0])} al año", f"Cámbiate a {nombre(m[1])}."
    return f"""<div class="panel" id="p-{p["id"]}" data-cat="{c}" data-mejor="{m[0]:.2f}" data-mejor-id="{m[1]["id"]}" data-nombre="{nombre(m[1])}">
<h2 class="hogar">{escape(p["nombre"])}: <span>{escape(p["detalle"])}</span></h2>
<div class="ahora-tienes">
<p><label for="t-{p["id"]}">¿Qué tienes ahora?</label>
<select id="t-{p["id"]}">{opciones}<option value="otro">Otra: escribo lo que pago</option></select></p>
<p class="importe" hidden><label for="i-{p["id"]}">Euros al {unidad}</label><input id="i-{p["id"]}" type="number" min="0" step="0.01" inputmode="decimal" autocomplete="off" data-veces="{1 if unidad == "año" else 12}"></p>
</div>
<div class="resultado">
<div role="status"><p class="titular">{titular}</p><p class="detalle">{detalle}</p></div>
<div class="barras">{barras(h[0], m[0], c)}</div>
{zona}{enlace(m[1], f"Ver la propuesta{icono('fuera')}", "boton")}
</div>
<h2 class="sub">De más barata a más cara</h2>
{lista(filas)}
</div>
"""


def comprobar_multi(multi, revisado):
    for g in multi["grupos"]:
        ids = [o["id"] for o in g["ofertas"]]
        assert len(ids) == len(set(ids)) and len(ids) >= 3, f"{g['id']}: ids repetidos o pocas ofertas"
        assert sum(o.get("propuesta", False) for o in g["ofertas"]) == 1, f"{g['id']}: tiene que haber una sola propuesta"
        for o in g["ofertas"]:
            quien = f"{g['id']}/{o['id']}"
            dias = (revisado - date.fromisoformat(o["comprobado"])).days
            assert 0 <= dias <= DIAS_MAX, f"{quien}: comprobado hace {dias} días"
            assert o["fuente"].startswith("https://") and o["web"].startswith("https://"), quien
            assert not o.get("hasta") or date.fromisoformat(o["hasta"]) >= revisado, f"{quien}: caducada"
            assert 0 <= o["precio"] <= 200, quien
            assert "separado" not in o or o["separado"] > o["precio"], f"{quien}: no ahorra frente a pagarlo por separado"


def seccion_multi(g):
    ofertas = sorted(g["ofertas"], key=lambda o: not o.get("propuesta", False))
    filas = []
    for o in ofertas:
        cuanto = f"{num(o['precio'], 2)} al mes" if o["precio"] else "Sin cuota"
        extra = f'<p class="separado">Ahorras {num((o["separado"] - o["precio"]) * 12)} al año. Por separado cuesta {num(o["separado"], 2)} al mes.</p>\n' if "separado" in o else ""
        filas.append(tarjeta(o, cuanto, 2, o.get("propuesta", False), extra))
    return vista(g, f"""{lista(filas)}
<p class="aviso">{escape(g["aviso"])}</p>""")


def vista(c, contenido):
    return f"""<section class="vista" id="{c["id"]}" data-color="{c["id"]}" aria-labelledby="h-{c["id"]}">
<div class="cabecera-vista"><a class="volver" href="#inicio">{icono("volver")}Inicio</a>
<h1 class="titulo" id="h-{c["id"]}" tabindex="-1">{icono(c["id"])}{escape(c["nombre"])}</h1>
<p>{escape(c["igual"])}</p></div>
{contenido}
</section>
"""


def acceso(id_, nombre_, grande, texto):
    return f"""<li><a data-color="{id_}" href="#{id_}">{icono(id_)}<span class="nombre">{escape(nombre_)}</span><span class="dato"><b>{escape(grande)}</b> {escape(texto)}</span></a></li>
"""


def novedades(historial):
    if len(historial) < 2:
        return "<p>Esta es la primera revisión. En la próxima verás aquí qué propuestas cambian y cuánto se mueven los precios.</p>"
    ahora, antes = historial[-1]["mejores"], historial[-2]["mejores"]
    lineas = []
    for k, v in ahora.items():
        a = antes.get(k)
        if not a:
            continue
        if a["tarifa"] != v["tarifa"]:
            lineas.append(f"<li><strong>{escape(v['perfil'])}:</strong> ahora proponemos {escape(v['tarifa'])} en lugar de {escape(a['tarifa'])}.</li>")
        elif abs(a["coste"] - v["coste"]) >= 1:
            verbo = "sube" if v["coste"] > a["coste"] else "baja"
            lineas.append(f"<li><strong>{escape(v['perfil'])}:</strong> {escape(v['tarifa'])} {verbo} {num(v['coste'] - a['coste'])} al año y sigue siendo la propuesta.</li>")
    desde = fecha(historial[-2]["fecha"])
    return f"<p>Comparado con el {desde}:</p><ul>{''.join(lineas)}</ul>" if lineas else f"<p>Nada ha cambiado desde el {desde}: las propuestas siguen siendo las más baratas.</p>"


def main():
    datos = json.loads((RAIZ / "datos/tarifas.json").read_text("utf-8"))
    multi = json.loads((RAIZ / "datos/multi.json").read_text("utf-8"))
    res = calcular(datos)
    comprobar_multi(multi, date.fromisoformat(datos["revisado"]))
    for cat in datos["categorias"]:
        for p in cat["perfiles"]:
            r = res[p["id"]]
            print(f"{cat['nombre']} / {p['nombre']}: {r['mejor'][1]['compania']} {r['mejor'][1]['tarifa']} {r['mejor'][0]:.0f} €/año; ahorro {r['habitual'][0] - r['mejor'][0]:.0f} € frente a {r['habitual'][1]['compania']}")
    if "--probar" in sys.argv:
        return
    ruta = RAIZ / "datos/historial.json"
    historial = json.loads(ruta.read_text("utf-8")) if ruta.exists() else []
    mejores = {p["id"]: dict(perfil=f"{c['nombre']}, {p['nombre'][0].lower() + p['nombre'][1:]}", tarifa=f"{res[p['id']]['mejor'][1]['compania']} {res[p['id']]['mejor'][1]['tarifa']}", coste=round(res[p["id"]]["mejor"][0], 2)) for c in datos["categorias"] for p in c["perfiles"]}
    for g in multi["grupos"]:
        o = next(o for o in g["ofertas"] if o.get("propuesta"))
        mejores[g["id"]] = dict(perfil=g["nombre"], tarifa=f"{o['compania']} {o['tarifa']}", coste=round(o["precio"] * 12, 2))
    historial = [h for h in historial if h["fecha"] < datos["revisado"]] + [dict(fecha=datos["revisado"], mejores=mejores)]
    ruta.write_text(json.dumps(historial, ensure_ascii=False, indent=1) + "\n", "utf-8")

    accesos = secciones = menu = ""
    for cat in datos["categorias"]:
        r = res[cat["perfiles"][0]["id"]]
        accesos += acceso(cat["id"], cat["nombre"], num(r["habitual"][0] - r["mejor"][0]), "menos al año")
        botones = "".join(f'<label><input type="radio" name="{cat["id"]}" value="{p["id"]}"{" checked" if k == 0 else ""}><span>{escape(p["nombre"])}</span></label>' for k, p in enumerate(cat["perfiles"]))
        paneles = "".join(panel(cat, p, res[p["id"]]) for p in cat["perfiles"])
        secciones += vista(cat, f"""<fieldset class="perfiles"><legend>Elige lo que más se parece a tu casa</legend><div>{botones}</div></fieldset>
{paneles}""")
    for g in multi["grupos"]:
        accesos += acceso(g["id"], g["nombre"], *g["sobre"])
        secciones += seccion_multi(g)
    for c in datos["categorias"] + multi["grupos"]:
        menu += f'<li class="cat"><a data-color="{c["id"]}" href="#{c["id"]}">{icono(c["id"])}{escape(c["nombre"])}</a></li>\n'
    hoy = date.fromisoformat(datos["revisado"])
    html = (RAIZ / "scripts/plantilla.html").read_text("utf-8")
    for clave, valor in dict(ICONOS=(RAIZ / "scripts/iconos.svg").read_text("utf-8"), MENU=menu, ACCESOS=accesos, SECCIONES=secciones, NOVEDADES=novedades(historial), REVISADO=fecha(datos["revisado"]), ISO=datos["revisado"], PROXIMA=fecha(proxima(hoy).isoformat())).items():
        html = html.replace("{{" + clave + "}}", valor)
    assert "{{" not in html
    (RAIZ / "index.html").write_text(html, "utf-8")


if __name__ == "__main__":
    main()
