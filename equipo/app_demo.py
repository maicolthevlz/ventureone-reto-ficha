"""Visor local de fichas VentureOne para una demostración del prototipo.

Uso:
    python equipo/pipeline_v02.py
    python equipo/app_demo.py

Abre http://127.0.0.1:8765. Solo escucha en el propio computador.
No reemplaza Power BI ni recomienda inversiones.
"""
from __future__ import annotations

import argparse
import html
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
FICHAS = ROOT / "salidas" / "fichas"
ID_VALIDO = re.compile(r"^INM-\d{2}$")
CATEGORIAS = {
    "educacion": "Educación",
    "salud": "Salud",
    "parques": "Parques",
    "abastecimiento": "Abastecimiento",
    "seguridad": "Seguridad",
    "cultura": "Cultura",
}


def cargar_fichas(carpeta: Path = FICHAS) -> list[dict]:
    """Leer SOLO las fichas de inmuebles, nunca archivos suministrados por URL."""
    fichas = []
    if carpeta.exists():
        for ruta in sorted(carpeta.glob("INM-??.json")):
            if not ID_VALIDO.fullmatch(ruta.stem):
                continue
            with ruta.open(encoding="utf-8") as archivo:
                ficha = json.load(archivo)
            if ficha.get("id_inmueble") != ruta.stem:
                raise ValueError(f"El ID no coincide con el archivo: {ruta.name}")
            fichas.append(ficha)
    if not fichas:
        raise FileNotFoundError(
            "No hay fichas. Ejecuta primero: python equipo/pipeline_v02.py"
        )
    return fichas


def esc(valor) -> str:
    return html.escape(str(valor if valor is not None else "No disponible"), quote=True)


def pesos(valor) -> str:
    return f"$ {valor:,.0f}".replace(",", ".") if isinstance(valor, (float, int)) else "Sin datos"


def numero(valor) -> str:
    return str(valor) if valor is not None else "Sin datos"


def tarjeta(etiqueta: str, valor, detalle: str = "") -> str:
    return (
        '<div class="metric"><span class="hint">' + esc(etiqueta) + "</span>"
        '<strong>' + esc(valor) + "</strong>"
        + ('<small>' + esc(detalle) + '</small>' if detalle else '') + "</div>"
    )


def tabla_comparables(items: list[dict]) -> str:
    if not items:
        return '<p class="muted">No hay comparables para estos criterios.</p>'
    cabecera = "<tr><th>Fuente</th><th>Área</th><th>Precio pedido</th><th>COP/m²</th><th>Trazabilidad</th></tr>"
    filas = []
    for item in items:
        filas.append(
            "<tr><td>" + esc(item.get("fuente")) +
            "</td><td>" + esc(numero(item.get("area_m2"))) +
            " m²</td><td>" + esc(pesos(item.get("precio"))) +
            "</td><td>" + esc(pesos(item.get("precio_m2"))) +
            "</td><td class='origin'>" + esc(item.get("origen")) + "</td></tr>"
        )
    return '<div class="scroll"><table><thead>' + cabecera + '</thead><tbody>' + "".join(filas) + "</tbody></table></div>"


def renderizar(fichas: list[dict], elegido: str) -> str:
    por_id = {f["id_inmueble"]: f for f in fichas}
    ficha = por_id.get(elegido, fichas[0])
    identificador = ficha["id_inmueble"]
    inmueble = ficha["inmueble"]
    mercado = ficha["mercado"]
    datos_precio = mercado["precio_m2"]
    entorno = ficha["entorno"]
    norma = ficha["norma"]
    calidad = ficha["calidad_datos_zona"]
    nivel = mercado["confianza"]["nivel"]
    comps = mercado["comparables"]

    opciones = "".join(
        '<option value="' + esc(f["id_inmueble"]) + '"' +
        (' selected' if f["id_inmueble"] == identificador else '') + ">" +
        esc(f["id_inmueble"] + " — " + f["inmueble"]["barrio"]) + "</option>"
        for f in fichas
    )

    maxima = max((f["mercado"]["precio_m2"]["mediana"] or 0 for f in fichas), default=1) or 1
    barras = []
    for f in fichas:
        actual = f["mercado"]["precio_m2"]["mediana"] or 0
        ident = f["id_inmueble"]
        barras.append(
            '<a class="barline ' + ("active" if ident == identificador else "") +
            '" href="/?id=' + quote(ident) + '"><span>' + esc(ident) +
            '</span><span class="track"><span class="fill" style="width:' +
            str(round(100 * actual / maxima, 2)) + '%"></span></span><span>' +
            esc(pesos(actual)) + "</span></a>"
        )

    equipamientos = entorno["equipamientos_en_radio"]
    equip = "".join(
        '<div class="equip"><span>' + esc(CATEGORIAS.get(categoria, categoria)) +
        '</span><b>' + esc(numero(cantidad)) + "</b></div>"
        for categoria, cantidad in equipamientos.items()
    )
    cercana = entorno.get("estacion_mas_cercana") or {}
    lat = inmueble["coordenadas"].get("lat")
    lon = inmueble["coordenadas"].get("lon")
    mapa = ""
    if isinstance(lat, (float, int)) and isinstance(lon, (float, int)):
        mapa_url = (
            "https://www.openstreetmap.org/?mlat=" + quote(str(lat)) +
            "&mlon=" + quote(str(lon)) + "#map=16/" +
            quote(str(lat)) + "/" + quote(str(lon))
        )
        mapa = '<a href="' + esc(mapa_url) + '" rel="noopener noreferrer" target="_blank">Ver ubicación aproximada en OpenStreetMap</a>'
    avisos = [f"Dato pendiente: {dato.replace('_', ' ')}" for dato in ficha.get("datos_faltantes", [])]
    if entorno["aproximado"]:
        avisos.append("Los equipamientos se calculan desde un punto aproximado del barrio")
    if norma["estado"] != "encontrado":
        avisos.append("POT: " + norma["estado"].replace("_", " "))
    alertas = "".join("<li>" + esc(a) + "</li>" for a in avisos)

    texto = r"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VentureOne Analytics · Visor de fichas</title>
<style>
:root{color-scheme:dark;--bg:#0b1423;--panel:#122239;--line:#314766;--ink:#eaf1ff;--muted:#9cb2d1;--mint:#40dcb7;--blue:#77a7ff}
*{box-sizing:border-box}body{margin:0;background:linear-gradient(130deg,#182c48,#0b1423 55%);font:15px/1.5 system-ui,sans-serif;color:var(--ink)}
main{max-width:1250px;margin:auto;padding:32px 20px 65px}.top{display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap}
.logo{color:var(--blue);font-size:13px;font-weight:800;letter-spacing:.16em}.tag{border:1px solid #42758e;border-radius:30px;padding:5px 12px;font-size:12px;color:var(--mint)}
h1{font-size:clamp(29px,4vw,48px);line-height:1.08;margin:18px 0 8px}h2{font-size:18px;margin:0 0 12px}.muted,.hint,small{color:var(--muted)}.lead{max-width:820px;margin:0 0 26px}
.layout{display:grid;grid-template-columns:1.05fr .95fr;gap:17px}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:13px}
.panel{padding:22px;border-radius:18px;background:var(--panel);border:1px solid var(--line)}.metric{padding:15px;border:1px solid #2c425f;border-radius:12px;background:#0d1d31;min-width:0}
.metric strong{display:block;font-size:22px}.metric span{display:block;font-size:12px}.metric small{display:block;font-size:11px}
select{padding:11px 12px;max-width:100%;width:330px;background:#0d1d31;color:var(--ink);border:1px solid #5a769c;border-radius:9px}
button{padding:11px 16px;background:var(--mint);border:0;border-radius:9px;font-weight:750;cursor:pointer}
.barline{display:grid;grid-template-columns:62px 1fr 115px;gap:9px;align-items:center;margin:12px 0;color:var(--ink);font-size:12px;text-decoration:none}
.barline.active{color:var(--mint)}.track{height:11px;border-radius:30px;background:#273e5b;overflow:hidden}.fill{display:block;height:100%;background:linear-gradient(90deg,var(--blue),var(--mint));border-radius:30px}
.barline:hover .fill{background:#ffd48b}.split{display:grid;grid-template-columns:1fr 1fr;gap:17px;margin:17px 0}
.equip{display:flex;justify-content:space-between;border-bottom:1px solid #2d4563;padding:8px 0}
ul{padding-left:20px;color:#f6d8a1}.scroll{width:100%;overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:10px;text-align:left;border-bottom:1px solid #2e4762;white-space:nowrap}th{color:var(--muted);font-weight:650}.origin{font-size:11px}
a{color:#94c2ff}.footer{font-size:12px;color:var(--muted);margin-top:24px}
@media(max-width:800px){.layout,.split{grid-template-columns:1fr}}@media(max-width:430px){.grid{grid-template-columns:1fr}.barline{grid-template-columns:53px 1fr 105px;font-size:11px}}
</style></head><body><main>
<div class="top"><div class="logo">VENTUREONE / ANALYTICS</div><div class="tag">DEMO INTERACTIVA · V0.2</div></div>
<h1>Del anuncio a la <span style="color:var(--mint)">ficha de mercado.</span></h1>
<p class="lead muted">Prototipo de Estud-IA con datos del reto. Los precios son pedidos, no precios de cierre. Esta herramienta no recomienda inversiones.</p>
<div class="layout"><section class="panel">
<h2>Comparación de inmuebles</h2><p class="muted">Mediana COP/m² según anuncios comparables. Selecciona una barra para abrir su ficha.</p>
<!--BARRAS-->
</section><section class="panel">
<h2>Consultar ficha de inmueble</h2>
<form method="get" action="/"><select name="id" aria-label="Inmueble"><!--OPCIONES--></select> <button type="submit">Consultar</button></form>
<p class="muted" style="margin:16px 0"><!--UBICACION--></p>
<div class="grid">
<!--TARJETAS-->
</div>
<p style="margin:16px 0"><a href="<!--DESCARGA-->">⬇ Descargar JSON de esta ficha</a></p>
</section></div>
<div class="split">
<section class="panel"><h2>Equipamientos · radio de 800 m</h2><!--EQUIPAMIENTO-->
<p class="muted">Estación más cercana: <!--ESTACION--> · <!--DISTANCIA--> m</p><!--MAPA--></section>
<section class="panel"><h2>Calidad y advertencias</h2>
<p>Zona: <!--ZONA--></p>
<div class="grid"><!--CALIDAD--></div>
<ul><!--ALERTAS--></ul>
</section></div>
<section class="panel"><h2>Propiedades comparables</h2>
<p class="muted">Se muestran el origen, la fuente, área, precio pedido y precio por m² de cada comparable para mantener trazabilidad.</p><!--TABLA-->
</section>
<p class="footer">Fuentes: CSV de anuncios suministrados para el reto y OpenStreetMap (ODbL). POT solo cuando haya capa disponible. No contiene datos de contacto ni realiza scraping.</p>
</main></body></html>"""
    tarjetas = "".join([
        tarjeta("Mediana COP/m²", pesos(datos_precio["mediana"])),
        tarjeta("Comparables", numero(datos_precio["n"]), "Confianza: " + nivel),
        tarjeta("Promedio COP/m²", pesos(datos_precio["promedio"])),
        tarjeta("Dispersión", f'{(datos_precio["coef_variacion"] or 0)*100:.2f} %'),
    ])
    cal_cards = "".join([
        tarjeta("Anuncios originales", calidad["anuncios_en_zona"]),
        tarjeta("Duplicados", calidad["duplicados_eliminados"]),
        tarjeta("Anuncios válidos", calidad["anuncios_validos"]),
        tarjeta("POT", norma["estado"].replace("_", " ")),
    ])
    reemplazos = {
        "<!--BARRAS-->": "".join(barras), "<!--OPCIONES-->": opciones,
        "<!--UBICACION-->": esc(inmueble["barrio"] + " · " + inmueble["municipio"] + " · " + identificador),
        "<!--TARJETAS-->": tarjetas,
        "<!--DESCARGA-->": "/descargar/" + quote(identificador) + ".json",
        "<!--EQUIPAMIENTO-->": equip,
        "<!--ESTACION-->": esc(cercana.get("nombre") or "Sin registro"),
        "<!--DISTANCIA-->": esc(numero(cercana.get("distancia_m"))),
        "<!--MAPA-->": mapa, "<!--ZONA-->": esc(inmueble["zona"]),
        "<!--CALIDAD-->": cal_cards, "<!--ALERTAS-->": alertas,
        "<!--TABLA-->": tabla_comparables(comps),
    }
    for k, v in reemplazos.items():
        texto = texto.replace(k, v)
    return texto


class DemoHandler(BaseHTTPRequestHandler):
    """Sólo endpoints GET de lectura sobre fichas generadas localmente."""

    def do_GET(self):
        ruta = urlsplit(self.path)
        try:
            fichas = cargar_fichas()
        except (FileNotFoundError, json.JSONDecodeError, ValueError) as exc:
            self._responder(str(exc).encode("utf-8"), 503, "text/plain; charset=utf-8")
            return

        if ruta.path == "/":
            elegido = parse_qs(ruta.query).get("id", ["INM-01"])[0]
            if not ID_VALIDO.fullmatch(elegido):
                elegido = "INM-01"
            self._responder(renderizar(fichas, elegido).encode("utf-8"), 200, "text/html; charset=utf-8")
        elif ruta.path.startswith("/descargar/"):
            item = ruta.path.removeprefix("/descargar/")
            if not item.endswith(".json") or not ID_VALIDO.fullmatch(item[:-5]):
                self.send_error(404)
                return
            buscada = next((f for f in fichas if f["id_inmueble"] == item[:-5]), None)
            if buscada is None:
                self.send_error(404)
                return
            contenido = (json.dumps(buscada, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            self._responder(contenido, 200, "application/json; charset=utf-8", item)
        elif ruta.path == "/health":
            self._responder(json.dumps({"estado": "ok", "fichas": len(fichas)}).encode(), 200, "application/json")
        else:
            self.send_error(404)

    def _responder(self, contenido: bytes, estado: int, tipo: str, nombre: str = ""):
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(contenido)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; img-src 'none'; form-action 'self'")
        if nombre:
            self.send_header("Content-Disposition", f'attachment; filename="{nombre}"')
        self.end_headers()
        self.wfile.write(contenido)


def main():
    parser = argparse.ArgumentParser(description="VentureOne: demo local de fichas")
    parser.add_argument("--port", type=int, default=8765, help="Puerto local, por defecto 8765")
    args = parser.parse_args()
    cargar_fichas()
    with ThreadingHTTPServer(("127.0.0.1", args.port), DemoHandler) as server:
        print(f"Abre http://127.0.0.1:{server.server_port}")
        print("Pulsa Ctrl+C para detener la demo.")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nServidor detenido.")


if __name__ == "__main__":
    main()
