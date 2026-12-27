#!/usr/bin/env python3
"""Comprueba los precios sin IA: abre las páginas de cada tarifa y busca su precio cerca de su nombre.

Confirma la fecha de las que encuentra, calcula la media del PVPC con datos de Red Eléctrica,
retira lo caducado y deja en datos/comprobacion.json lo que hay que mirar a mano.
Nunca cambia el precio de una tarifa: si no lo encuentra, la deja pendiente.
"""
import html, json, re, unicodedata, urllib.error, urllib.request, urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
HOY = datetime.now(ZoneInfo("Europe/Madrid")).date()
AGENTE = "Mozilla/5.0 (compatible; tarifas-hogar/1.0; +https://github.com/rvillalba1983/tarifas-hogar)"
VENTANA = 1500  # caracteres alrededor del precio para buscar el nombre
CERCA = 300  # y para los gigas o megas
DIAS_MAX = 20


def abrir(url, tipo="text/html"):
    p = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept": tipo, "Accept-Language": "es-ES,es"})
    with urllib.request.urlopen(p, timeout=25) as r:
        return r.read(8_000_000).decode(r.headers.get_content_charset() or "utf-8", "replace")


def normal(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r" (?=[%€])", "", re.sub(r"\s+", " ", t))


def permitido(urls):
    """Respeta el robots.txt de cada web; si no se puede leer, no entra."""
    base = "{0.scheme}://{0.netloc}".format(urlsplit(urls[0]))
    robots = urllib.robotparser.RobotFileParser()
    try:
        robots.parse(abrir(base + "/robots.txt", "text/plain").splitlines())
    except urllib.error.HTTPError as e:
        if e.code not in (404, 410):
            return {u: f"robots.txt responde {e.code}" for u in urls}
        robots.parse([])
    except Exception as e:
        return {u: f"robots.txt: {type(e).__name__}" for u in urls}
    return {u: None if robots.can_fetch(AGENTE, u) else "robots.txt no lo permite" for u in urls}


def sitio(urls):
    """Lee, de una en una, las páginas de una misma web."""
    res = {}
    for u, motivo in permitido(urls).items():
        if motivo:
            res[u] = (None, motivo)
            continue
        try:
            t = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", abrir(u))
            res[u] = (normal(html.unescape(re.sub(r"<[^>]+>", " ", t))), None)
        except Exception as e:
            res[u] = (None, f"{type(e).__name__} {getattr(e, 'code', '')}".strip())
    return res


def patron(n, euros):
    """El número escrito a la española o a la inglesa. Los precios enteros llevan que ir con su €."""
    entero, _, dec = f"{n:.6f}".rstrip("0").partition(".")
    if dec:
        return rf"(?<![\d.,]){entero}[.,]{dec}0*(?!\d)"
    return rf"(?<![\d.,]){entero}(?:[.,]0+)?(?!\d|[.,]\d)" + (r" ?(?:€|euros)" if euros else r" ?%?")


def numeros(cat, o):
    c = o.get("comprobar", {})
    if "numeros" in c or "textos" in c:
        return [patron(n, n >= 1) for n in c.get("numeros", [])] + [rf"(?<![\d.,]){re.escape(normal(t))}" for t in c.get("textos", [])]
    if cat == "luz":
        return [patron(n, False) for n in dict.fromkeys(o["energia"])]
    if cat == "gas":
        return [patron(n, False) for n in o["fijo"] + o["kwh"]]
    if cat == "seguro":
        return [patron(o["anual"], True)]
    if cat == "banco":
        return [patron(o["intereses"][0][0], False) + "%"] if o["intereses"] else [patron(o["comision"], True)]
    return [patron(o[k], True) for k in ("precio", "precio_despues") if o.get(k)]


def rasgos(o):
    """Gigas, megas o créditos de la tarifa: tienen que salir pegados al precio."""
    t = normal(o["tarifa"])
    r = [rf"(?<!\d){n} ?{u}" for n, u in re.findall(r"(\d+) (gb|mb|creditos)", t)]
    return r + (["ilimitad"] if "ilimitad" in t else [])


def confirma(texto, o, patrones):
    """Los números, cerca del nombre de la compañía; y los rasgos de la tarifa, cerca del precio."""
    if not patrones:
        return False
    claves = [re.escape(normal(k)) for k in o.get("comprobar", {}).get("buscar", [o["compania"]])]
    for m in re.finditer(patrones[0], texto):
        lejos = texto[max(0, m.start() - VENTANA):m.end() + VENTANA]
        cerca = texto[max(0, m.start() - CERCA):m.end() + CERCA]
        if any(re.search(k, lejos) for k in claves) and all(re.search(p, lejos) for p in patrones) and all(re.search(p, cerca) for p in rasgos(o)):
            return True
    return False


def pvpc():
    """Media de los últimos 12 meses por periodo (punta, llano, valle), en €/kWh sin impuestos."""
    sumas = {k: [0, 0] for k in "plv"}
    fin = HOY - timedelta(days=1)
    dia = fin - timedelta(days=364)
    while dia <= fin:
        hasta = min(dia + timedelta(days=27), fin)
        d = json.loads(abrir(f"https://apidatos.ree.es/es/datos/mercados/precios-mercados-tiempo-real?start_date={dia}T00:00&end_date={hasta}T23:59&time_trunc=hour", "application/json"))
        serie = next(s for s in d["included"] if s["id"] == "1001" or "PVPC" in s["type"])
        for v in serie["attributes"]["values"]:
            t = datetime.fromisoformat(v["datetime"])
            h = t.hour
            k = "v" if t.weekday() > 4 or h < 8 else "p" if 10 <= h < 14 or 18 <= h < 22 else "l"
            sumas[k][0] += v["value"]; sumas[k][1] += 1
        dia = hasta + timedelta(days=1)
    assert sum(n for _, n in sumas.values()) > 8500, "faltan horas"
    e = [round(s / n / 1000, 4) for s, n in sumas.values()]
    assert all(0.03 < x < 0.5 for x in e), e
    return e


def main():
    ficheros = {n: json.loads((RAIZ / f"datos/{n}.json").read_text("utf-8")) for n in ("tarifas", "multi")}
    grupos = ficheros["tarifas"]["categorias"] + ficheros["multi"]["grupos"]
    webs = {}
    for g in grupos:
        for o in g["ofertas"]:
            for u in (o["web"], o["fuente"]):
                webs.setdefault(urlsplit(u).netloc, {})[u] = 1
    with ThreadPoolExecutor(8) as ex:
        paginas = {u: r for d in ex.map(sitio, [list(v) for v in webs.values()]) for u, r in d.items()}

    confirmadas, pendientes, retiradas = [], {}, {}
    for g in grupos:
        for o in list(g["ofertas"]):
            quien = f"{g['id']}/{o['id']}"
            if o["id"] == "pvpc":
                try:
                    o["energia"] = pvpc()
                    o["comprobado"] = HOY.isoformat()
                    confirmadas.append(quien)
                except Exception as e:
                    pendientes[quien] = f"Red Eléctrica: {type(e).__name__} {e}"
                continue
            patrones = numeros(g["id"], o)
            urls = list(dict.fromkeys((o["web"], o["fuente"])))
            vista = next((u for u in urls if paginas[u][0] and confirma(paginas[u][0], o, patrones)), None)
            caducada = o.get("hasta") and date.fromisoformat(o["hasta"]) < HOY
            vieja = (HOY - date.fromisoformat(o["comprobado"])).days > DIAS_MAX
            if caducada or (vieja and not vista):
                retiradas[quien] = dict(motivo="oferta caducada" if caducada else "demasiado tiempo sin confirmar", tarifa=o)
                g["ofertas"].remove(o)
            elif vista:
                o["comprobado"] = HOY.isoformat()
                confirmadas.append(quien)
            else:
                pendientes[quien] = "; ".join(f"{urlsplit(u).netloc}: {paginas[u][1] or f'el precio no aparece junto al nombre ({len(paginas[u][0])} caracteres leídos)'}" for u in urls)
    ficheros["tarifas"]["revisado"] = HOY.isoformat()
    for n, d in ficheros.items():
        (RAIZ / f"datos/{n}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", "utf-8")
    (RAIZ / "datos/comprobacion.json").write_text(json.dumps(dict(fecha=HOY.isoformat(), confirmadas=confirmadas, pendientes=pendientes, retiradas=retiradas), ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"{len(confirmadas)} confirmadas, {len(pendientes)} pendientes, {len(retiradas)} retiradas")
    for k, v in pendientes.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
