"""VentureOne Analytics v0.2 — motor independiente para el equipo Estud-IA.

Lee las entradas públicas del reto, construye 11 fichas JSON y exporta CSV
con la información necesaria para crear el dashboard en Power BI Desktop.
No usa scraping, servicios de inversión ni código de referencia de organizadores.
"""
from __future__ import annotations

import csv
import json
import math
import statistics
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path

try:
    import yaml
except ImportError as exc:
    raise SystemExit("Falta PyYAML. Instala: python -m pip install PyYAML") from exc

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "salidas" / "fichas"
OUT_BI = ROOT / "salidas" / "powerbi"


def read_csv(relative_path: str) -> list[dict]:
    with (ROOT / relative_path).open(newline="", encoding="utf-8-sig") as fp:
        return list(csv.DictReader(fp))


def read_json(relative_path: str):
    with (ROOT / relative_path).open(encoding="utf-8") as fp:
        return json.load(fp)


def number(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def normalize(text):
    raw = str(text or "").lower().replace("?", "").strip()
    raw = "".join(char for char in unicodedata.normalize("NFD", raw)
                  if unicodedata.category(char) != "Mn")
    return " ".join(raw.split())


def build_state_lookup(params):
    return {normalize(value): state
            for state, variants in params["estados"].items()
            for value in variants}


def deduplicate(anuncios, params):
    kept, seen_ids, seen_combos = [], set(), set()
    keys = params["deduplicacion"]["claves_sin_id"]
    for anuncio in anuncios:
        ad_id = (anuncio.get("id_anuncio") or "").strip()
        combo = tuple(anuncio.get(field, "") for field in keys)
        if (ad_id and ad_id in seen_ids) or combo in seen_combos:
            continue
        if ad_id:
            seen_ids.add(ad_id)
        seen_combos.add(combo)
        kept.append(anuncio)
    return kept


def rejection_reason(ad, params, lookup):
    area, price = number(ad.get("area_m2")), number(ad.get("precio"))
    if not area or area <= 0:
        return "sin_area"
    if not price or price <= 0:
        return "sin_precio"
    lower, upper = params["comparables"]["rango_precio_m2_valido"]
    if not (lower <= price / area <= upper):
        return "precio_m2_fuera_rango"
    if normalize(ad.get("estado")) not in lookup:
        return "estado_sin_clasificar"
    if ad.get("tipo_precio") not in params["comparables"]["tipos_precio"]:
        return "tipo_precio_no_aceptado"
    return None


def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = [math.radians(float(x))
                              for x in (lat1, lon1, lat2, lon2)]
    delta_lat, delta_lon = lat2 - lat1, lon2 - lon1
    a = (math.sin(delta_lat / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2)
    return 6371008.8 * 2 * math.asin(min(1, math.sqrt(a)))


def summarize(values):
    if not values:
        return {"n": 0, "mediana": None, "promedio": None, "minimo": None,
                "maximo": None, "desviacion": None, "coef_variacion": None}
    mean = statistics.mean(values)
    std = statistics.stdev(values) if len(values) > 1 else None
    return {"n": len(values), "mediana": round(statistics.median(values)),
            "promedio": round(mean), "minimo": round(min(values)),
            "maximo": round(max(values)),
            "desviacion": round(std) if std is not None else None,
            "coef_variacion": round(std / mean, 4) if std is not None and mean else None}


def confidence(summary, params):
    n, cv = summary["n"], summary["coef_variacion"]
    for level in ("alta", "media"):
        rule = params["confianza"][level]
        if cv is not None and n >= rule["min_comparables"] and cv <= rule["max_coef_variacion"]:
            return {"nivel": level, "motivo": f"{n} comparables; variación {cv:.2%} dentro del límite"}
    return {"nivel": "baja", "motivo": f"{n} comparables; muestra o dispersión insuficiente"}


def feature_distance(lat, lon, feature):
    geom = feature.get("geometry") or {}
    if geom.get("type") != "Point":
        return None
    coords = geom.get("coordinates") or []
    if len(coords) < 2:
        return None
    return haversine(lat, lon, coords[1], coords[0])


def make_environment(prop, transporte, equipment, params):
    lat, lon = number(prop.get("lat")), number(prop.get("lon"))
    radius = params["entorno"]["radio_busqueda_m"]
    categories = list(params["entorno"]["categorias_equipamientos"])
    if lat is None or lon is None:
        return {"radio_busqueda_m": radius, "estacion_mas_cercana": None,
                "estaciones_en_radio": 0,
                "equipamientos_en_radio": dict.fromkeys(categories, 0),
                "aproximado": True}
    stations = []
    for item in transporte["features"]:
        info = item.get("properties") or {}
        if info.get("sistema") not in params["entorno"]["sistemas_transporte"]:
            continue
        distance = feature_distance(lat, lon, item)
        if distance is not None:
            stations.append((distance, info))
    stations.sort(key=lambda pair: pair[0])
    closest = None
    if stations:
        distance, info = stations[0]
        closest = {"nombre": info.get("nombre"), "sistema": info.get("sistema"),
                   "distancia_m": round(distance)}
    counts = dict.fromkeys(categories, 0)
    for item in equipment["features"]:
        info = item.get("properties") or {}
        category = info.get("categoria")
        if category not in counts:
            continue
        distance = feature_distance(lat, lon, item)
        if distance is not None and distance <= radius:
            counts[category] += 1
    return {"radio_busqueda_m": radius, "estacion_mas_cercana": closest,
            "estaciones_en_radio": sum(d <= radius for d, _ in stations),
            "equipamientos_en_radio": counts,
            "aproximado": prop.get("precision_coordenadas") != "cruce"}


def point_in_ring(lon, lat, ring):
    inside = False
    for i in range(len(ring)):
        x1, y1 = ring[i - 1][:2]
        x2, y2 = ring[i][:2]
        if (y1 > lat) != (y2 > lat):
            xcross = (x2 - x1) * (lat - y1) / (y2 - y1) + x1
            if lon < xcross:
                inside = not inside
    return inside


def in_geometry(lon, lat, geometry):
    kind, coordinates = geometry.get("type"), geometry.get("coordinates") or []
    polygons = [coordinates] if kind == "Polygon" else coordinates if kind == "MultiPolygon" else []
    for polygon in polygons:
        if polygon and point_in_ring(lon, lat, polygon[0]):
            if not any(point_in_ring(lon, lat, hole) for hole in polygon[1:]):
                return True
    return False


def make_norm(prop, pot, params):
    norm = params["norma"]
    if prop.get("municipio") not in norm["municipios_cubiertos"]:
        return {"tratamiento_pot": None, "estado": "no_disponible",
                "motivo": "Municipio fuera de cobertura de la capa POT"}
    if pot is None:
        return {"tratamiento_pot": None, "estado": "pendiente_capa",
                "motivo": f"Falta {norm['archivo_pot']}"}
    lat, lon = number(prop.get("lat")), number(prop.get("lon"))
    if lat is not None and lon is not None:
        for feature in pot.get("features", []):
            if in_geometry(lon, lat, feature.get("geometry") or {}):
                value = (feature.get("properties") or {}).get(norm["campo_tratamiento"])
                return {"tratamiento_pot": value, "estado": "encontrado" if value else "fuera_de_capa",
                        "motivo": "Tratamiento consultado en capa POT" if value else "Sin valor en polígono"}
    return {"tratamiento_pot": None, "estado": "fuera_de_capa",
            "motivo": "Sin polígono POT coincidente"}


def export_csv(path, rows, headers):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    params = yaml.safe_load((ROOT / "config/parametros.yaml").read_text(encoding="utf-8"))
    raw = read_csv("data/anuncios_muestra.csv")
    properties = read_csv("data/inmuebles_prueba.csv")
    transport = read_json("data/geo/transporte.geojson")
    equipment = read_json("data/geo/equipamientos.geojson")
    pot_path = ROOT / params["norma"]["archivo_pot"]
    pot = json.loads(pot_path.read_text(encoding="utf-8")) if pot_path.exists() else None
    lookup = build_state_lookup(params)

    unique = deduplicate(raw, params)
    valid = []
    invalid_by_zone = {}
    for ad in unique:
        problem = rejection_reason(ad, params, lookup)
        if problem:
            invalid_by_zone.setdefault(ad["zona"], Counter())[problem] += 1
        else:
            valid.append({**ad, "_estado": lookup[normalize(ad["estado"])],
                          "_area": number(ad["area_m2"]),
                          "_price": number(ad["precio"]),
                          "_psm": number(ad["precio"]) / number(ad["area_m2"])})

    quality = {}
    for zone in sorted({ad["zona"] for ad in raw}):
        total = sum(ad["zona"] == zone for ad in raw)
        n_unique = sum(ad["zona"] == zone for ad in unique)
        quality[zone] = {"anuncios_en_zona": total,
                         "duplicados_eliminados": total - n_unique,
                         "anuncios_unicos": n_unique,
                         "anuncios_invalidos": dict(invalid_by_zone.get(zone, {})),
                         "anuncios_validos": sum(ad["zona"] == zone for ad in valid)}

    OUT_JSON.mkdir(parents=True, exist_ok=True)
    fichas, flat, comparable_rows, context_rows, equipment_rows = [], [], [], [], []
    area_tolerance = params["comparables"]["tolerancia_area"]
    for prop in properties:
        state = lookup.get(normalize(prop["estado"]), "sin_clasificar")
        zone, area = prop["zona"], number(prop["area_m2"])
        own_ad = next((ad for ad in raw if ad["origen"] == prop["origen"]), None)
        own_price = number(own_ad.get("precio")) if own_ad else None
        own_id = prop.get("id_anuncio", "")
        comps = []
        for ad in valid:
            if ad["zona"] != zone or ad["_estado"] != state:
                continue
            if not area * (1 - area_tolerance) <= ad["_area"] <= area * (1 + area_tolerance):
                continue
            same_id = bool(own_id and ad.get("id_anuncio") == own_id)
            same_combo = (own_price is not None and ad["_area"] == area and ad["_price"] == own_price)
            if same_id or same_combo:
                continue
            comps.append(ad)
        comps.sort(key=lambda ad: ad["_psm"])
        stats = summarize([ad["_psm"] for ad in comps])
        comparable_items = [{"origen": ad["origen"], "id_anuncio": ad["id_anuncio"],
                             "fuente": ad["fuente"], "area_m2": ad["_area"],
                             "precio": round(ad["_price"]), "precio_m2": round(ad["_psm"])}
                            for ad in comps]
        zone_context = {}
        for candidate in params["estados"]:
            group = [ad["_psm"] for ad in valid if ad["zona"] == zone and ad["_estado"] == candidate]
            zone_context[candidate] = {"n": len(group),
                                       "mediana": round(statistics.median(group)) if group else None}
            context_rows.append({"id_inmueble": prop["id_inmueble"], "zona": zone,
                                 "estado": candidate, **zone_context[candidate]})
        environment = make_environment(prop, transport, equipment, params)
        norm = make_norm(prop, pot, params)
        missing = []
        if not prop.get("direccion"):
            missing.append("direccion")
        if prop.get("precision_coordenadas") != "cruce":
            missing.append("coordenadas_exactas")
        if any(not ad.get("fecha") for ad in comps):
            missing.append("fecha_publicacion_comparables")
        if not any(ad["tipo_precio"] == "cierre" for ad in comps):
            missing.append("precios_de_cierre")
        ficha = {
            "id_inmueble": prop["id_inmueble"],
            "inmueble": {"direccion": prop.get("direccion") or None,
                         "barrio": prop["barrio"], "municipio": prop["municipio"],
                         "zona": zone, "area_m2": area,
                         "estado_texto": prop["estado"], "estado": state,
                         "coordenadas": {"lat": number(prop.get("lat")),
                                         "lon": number(prop.get("lon")),
                                         "precision": prop.get("precision_coordenadas"),
                                         "fuente": prop.get("fuente_coordenadas")}},
            "mercado": {"estado_referencia": state, "precio_m2": stats,
                        "confianza": confidence(stats, params),
                        "comparables": comparable_items,
                        "precio_m2_por_estado_en_zona": zone_context},
            "calidad_datos_zona": quality[zone],
            "entorno": environment, "norma": norm, "datos_faltantes": missing,
            "metadatos": {"version_parametros": params["version"],
                          "fecha_generacion": date.today().isoformat(),
                          "fecha_capas_osm": transport.get("metadata", {}).get("fecha_osm"),
                          "fuentes": ["data/anuncios_muestra.csv", "OpenStreetMap (ODbL)"]}
        }
        (OUT_JSON / f"{prop['id_inmueble']}.json").write_text(
            json.dumps(ficha, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        fichas.append(ficha)
        station = environment["estacion_mas_cercana"] or {}
        flat.append({"id_inmueble": prop["id_inmueble"], "zona": zone,
                     "municipio": prop["municipio"], "barrio": prop["barrio"],
                     "direccion": prop.get("direccion") or "Sin dirección",
                     "area_m2": area, "estado": state,
                     "latitud": number(prop.get("lat")), "longitud": number(prop.get("lon")),
                     "precision_ubicacion": prop.get("precision_coordenadas"),
                     "entorno_aproximado": environment["aproximado"],
                     "precio_m2_mediana": stats["mediana"],
                     "precio_m2_promedio": stats["promedio"],
                     "precio_m2_minimo": stats["minimo"], "precio_m2_maximo": stats["maximo"],
                     "comparables_n": stats["n"], "coef_variacion": stats["coef_variacion"],
                     "confianza": ficha["mercado"]["confianza"]["nivel"],
                     "estacion_cercana": station.get("nombre"),
                     "sistema_transporte": station.get("sistema"),
                     "distancia_estacion_m": station.get("distancia_m"),
                     "estaciones_en_radio": environment["estaciones_en_radio"],
                     "norma_estado": norm["estado"], "tratamiento_pot": norm["tratamiento_pot"],
                     "datos_faltantes": "; ".join(missing)})
        for ad in comparable_items:
            comparable_rows.append({"id_inmueble": prop["id_inmueble"], **ad})
        for category, count in environment["equipamientos_en_radio"].items():
            equipment_rows.append({"id_inmueble": prop["id_inmueble"],
                                   "categoria": category, "cantidad": count})

    OUT_BI.mkdir(parents=True, exist_ok=True)
    export_csv(OUT_BI / "fichas.csv", flat, list(flat[0]))
    export_csv(OUT_BI / "comparables.csv", comparable_rows,
               ["id_inmueble", "origen", "id_anuncio", "fuente", "area_m2", "precio", "precio_m2"])
    export_csv(OUT_BI / "contexto_mercado.csv", context_rows,
               ["id_inmueble", "zona", "estado", "n", "mediana"])
    export_csv(OUT_BI / "equipamientos.csv", equipment_rows,
               ["id_inmueble", "categoria", "cantidad"])
    export_csv(OUT_BI / "calidad_zonas.csv", [
        {"zona": zone, **{k: v for k, v in stats.items() if k != "anuncios_invalidos"},
         "anuncios_invalidos": sum(stats["anuncios_invalidos"].values())}
        for zone, stats in quality.items()],
        ["zona", "anuncios_en_zona", "duplicados_eliminados", "anuncios_unicos",
         "anuncios_invalidos", "anuncios_validos"])
    export_csv(OUT_BI / "anuncios_validos.csv", [
        {"id_anuncio": ad["id_anuncio"], "origen": ad["origen"], "fuente": ad["fuente"],
         "zona": ad["zona"], "municipio": ad["municipio"], "barrio": ad["barrio"],
         "estado": ad["_estado"], "area_m2": ad["_area"],
         "precio": round(ad["_price"]), "precio_m2": round(ad["_psm"])}
        for ad in valid],
        ["id_anuncio", "origen", "fuente", "zona", "municipio", "barrio",
         "estado", "area_m2", "precio", "precio_m2"])
    print(f"✓ {len(raw)} anuncios; {len(unique)} únicos; {len(valid)} válidos")
    print(f"✓ {len(fichas)} fichas JSON en: {OUT_JSON}")
    print(f"✓ 6 archivos CSV para Power BI en: {OUT_BI}")
    print("Validar con: python validacion/validar.py salidas/fichas")


if __name__ == "__main__":
    main()
