#!/usr/bin/env python3
"""
comet_downloader.py — Descarga interferogramas recortados del portal COMET VolcanoDB.

A diferencia de licsar_downloader.py (que descarga PNGs genéricos del frame completo),
este script descarga JPGs recortados al volcán específico desde comet-volcanodb.org.

Productos descargados:
  - Últimos N interferogramas como JPG (fase+coherencia combinados, ~96KB c/u)
  - Probabilidad de deformación (deep learning, 0-1)

Outputs:
  docs/licsar/{Volcán}/comet/{par_fechas}.jpg  — interferogramas recortados
  docs/licsar/catalog.json                     — catálogo actualizado con datos COMET

Uso:
  python comet_downloader.py              # todos los volcanes
  python comet_downloader.py --test       # solo 3 volcanes de prueba
"""

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ---------------------------------------------------------------------------
# Configuración: lo compartido viene de licsar_common; aquí solo lo específico.
# ---------------------------------------------------------------------------
from licsar_common import (
    DOCS_DIR,
    REGION,
    COMET_DATA_BASE,
    COMET_IMGS_BASE,
    HEADERS,
    NOMBRE_A_COMET,
    TEST_VOLCANES,
    MAX_RETRIES,
    safe_dir_name,
    fetch_json,
    cargar_comet_frames,
    mapear_volcanes,
    calcular_frescura,
    candidatos_frame,
    elegir_frame,
)

DOCS_DIR.mkdir(parents=True, exist_ok=True)

REQUEST_TIMEOUT = 45
DELAY = 1.0
MAX_INTERFEROGRAMAS = 10  # últimos N pares a descargar

# Los mapas de probabilidad (heatmaps ML) viven en una carpeta distinta a los
# interferogramas: .../images/prob_images/ en vez de .../images/licsar_images/.
# Se deriva de COMET_IMGS_BASE para mantenerse en sync si cambia el host.
COMET_PROBMAP_BASE = COMET_IMGS_BASE.replace("licsar_images", "prob_images")


# ---------------------------------------------------------------------------
# Funciones de descarga
# ---------------------------------------------------------------------------

def descargar_jpg(url: str, dest: Path) -> bool:
    """Descarga un JPG. Retorna True si exitoso."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            r = requests.get(url, timeout=REQUEST_TIMEOUT, headers=HEADERS, stream=True)
            if r.status_code != 200:
                return False
            dest.write_bytes(r.content)
            return True
        except requests.exceptions.Timeout:
            if attempt < MAX_RETRIES:
                time.sleep(2)
            else:
                return False
        except Exception:
            return False
    return False


# cargar_comet_frames y mapear_volcanes ahora viven en licsar_common (importados arriba)


# ---------------------------------------------------------------------------
# Procesamiento por volcán
# ---------------------------------------------------------------------------

def procesar_volcan_comet(nombre: str, comet_key: str, frames: list,
                          frame_previo: str | None = None) -> dict | None:
    """Procesa un volcán: descarga interferogramas y probabilidad desde COMET.

    frame_previo: frame usado en el run anterior. Si cambia, se re-descargan los JPG:
    se nombran solo por par de fechas y dos frames de la misma pista comparten fechas.
    """
    if not frames:
        print(f"  Sin frames en COMET")
        return None

    # Seleccionar frame: el de última adquisición más reciente (ver licsar_common.elegir_frame).
    # Se pide el listado de pares de cada candidato; el del elegido se reutiliza abajo.
    evaluados = []
    datos_por_frame = {}
    for cand in candidatos_frame(frames):
        url = f"{COMET_DATA_BASE}/licsar_data/{REGION}/{comet_key}_{cand['id']}.json"
        data = fetch_json(url)
        time.sleep(DELAY)
        fechas = (data or {}).get("dates") or []
        ultima = fechas[-1].split(" - ")[-1] if fechas else None
        datos_por_frame[cand["id"]] = data
        evaluados.append((cand, ultima))
        print(f"    candidato {cand['id']}: último par {ultima or 'sin datos'}")
    frame = elegir_frame(evaluados)
    frame_id = frame["id"]
    print(f"  Frame COMET: {frame_id} (size={frame.get('size', 0)//1024}KB)")
    forzar = frame_previo is not None and frame_previo != frame_id
    if forzar:
        print(f"  Cambio de frame {frame_previo} -> {frame_id}: se re-descargan las imágenes")

    # --- Interferogramas ---
    licsar_data = datos_por_frame.get(frame_id)

    interferogramas = []
    if licsar_data and licsar_data.get("count", 0) > 0:
        count = licsar_data["count"]
        dates = licsar_data.get("dates", [])
        images = licsar_data.get("images", [])
        print(f"  Interferogramas: {count} (desde {dates[0]} hasta {dates[-1]})")

        # Descargar últimos N
        n = min(MAX_INTERFEROGRAMAS, len(images))
        volcan_dir = DOCS_DIR / safe_dir_name(nombre) / "comet"
        volcan_dir.mkdir(parents=True, exist_ok=True)

        descargados = 0
        for i in range(len(images) - n, len(images)):
            img_name = images[i]
            date_pair = dates[i]
            # Normalizar par de fechas para filename
            par_clean = date_pair.replace(" - ", "_").replace("-", "")
            # Formato: YYYYMMDD_YYYYMMDD
            parts = date_pair.split(" - ")
            if len(parts) == 2:
                par_clean = parts[0].replace("-", "") + "_" + parts[1].replace("-", "")

            dest = volcan_dir / f"{par_clean}.jpg"
            img_url = f"{COMET_IMGS_BASE}/{REGION}/{comet_key}_{frame_id}/{img_name}"

            if forzar or not dest.exists() or dest.stat().st_size < 100:
                ok = descargar_jpg(img_url, dest)
                if ok:
                    descargados += 1
                time.sleep(DELAY * 0.5)
            else:
                descargados += 1  # ya existe

            interferogramas.append({
                "par": par_clean,
                "fecha": date_pair,
                "imagen": f"comet/{par_clean}.jpg",
            })

        print(f"  Descargados: {descargados}/{n} JPGs")
    else:
        print(f"  Sin datos de interferogramas en COMET")

    # --- Probabilidad de deformación ---
    prob_url = f"{COMET_DATA_BASE}/prob_data/{REGION}/{comet_key}_{frame_id}.json"
    prob_data = fetch_json(prob_url)
    time.sleep(DELAY)

    prob_deformacion = None
    prob_max_reciente = None
    prob_serie = None
    probmaps = []
    if prob_data and prob_data.get("count", 0) > 0:
        means = prob_data.get("means", [])
        maxs = prob_data.get("maxs", [])
        pdates = prob_data.get("dates", [])
        if means:
            # Últimos 5 valores promedio
            recientes = means[-5:]
            prob_deformacion = max(recientes)
        if maxs:
            prob_max_reciente = max(maxs[-5:])
        # Serie temporal completa de probabilidad ML (para graficar en el dashboard).
        # Se submuestrea a ~150 puntos para no inflar catalog.json, usando la
        # fecha más reciente de cada par.
        if pdates and means:
            n = len(pdates)
            paso = max(1, n // 150)
            sd, sm, sx = [], [], []
            for k in range(0, n, paso):
                par = pdates[k]
                fecha_fin = par.split(" - ")[-1] if " - " in par else par
                sd.append(fecha_fin)
                sm.append(round(means[k], 3) if k < len(means) else None)
                sx.append(round(maxs[k], 3) if k < len(maxs) else None)
            prob_serie = {"dates": sd, "means": sm, "maxs": sx}
        print(f"  Probabilidad: mean={prob_deformacion:.3f}, max={prob_max_reciente:.3f}"
              f" (serie {len(prob_serie['dates']) if prob_serie else 0} pts)")

        # --- Mapas de probabilidad (heatmaps ML: DÓNDE detecta deformación) ---
        # Reutiliza la MISMA respuesta prob_data; no se vuelve a descargar el JSON.
        pimages = prob_data.get("images", [])
        if pimages:
            n_pm = min(MAX_INTERFEROGRAMAS, len(pimages))
            probmap_dir = DOCS_DIR / safe_dir_name(nombre) / "probmap"
            probmap_dir.mkdir(parents=True, exist_ok=True)

            pm_descargados = 0
            for i in range(len(pimages) - n_pm, len(pimages)):
                img_name = pimages[i]
                date_pair = pdates[i] if i < len(pdates) else ""
                # Formato par: YYYYMMDD_YYYYMMDD (igual que interferogramas)
                par_clean = date_pair.replace(" - ", "_").replace("-", "")
                parts = date_pair.split(" - ")
                if len(parts) == 2:
                    par_clean = parts[0].replace("-", "") + "_" + parts[1].replace("-", "")

                dest = probmap_dir / f"{par_clean}.jpg"
                img_url = f"{COMET_PROBMAP_BASE}/{REGION}/{comet_key}_{frame_id}/{img_name}"

                if forzar or not dest.exists() or dest.stat().st_size < 100:
                    ok = descargar_jpg(img_url, dest)
                    if ok:
                        pm_descargados += 1
                    time.sleep(DELAY * 0.5)
                else:
                    pm_descargados += 1  # ya existe

                probmaps.append({
                    "par": par_clean,
                    "fecha": date_pair,
                    "imagen": f"probmap/{par_clean}.jpg",
                })

            print(f"  Mapas de probabilidad: {pm_descargados}/{n_pm} JPGs")
    else:
        print(f"  Sin datos de probabilidad")

    return {
        "key": comet_key,
        "frame": frame_id,
        "total_interferogramas": licsar_data.get("count", 0) if licsar_data else 0,
        "interferogramas": interferogramas,
        "prob_deformacion": prob_deformacion,
        "prob_max": prob_max_reciente,
        "prob_serie": prob_serie,
        "probmaps": probmaps,
    }


# ---------------------------------------------------------------------------
# Integración con catálogo existente
# ---------------------------------------------------------------------------

def cargar_catalog_existente() -> dict:
    """Carga el catalog.json existente (generado por licsar_downloader.py)."""
    catalog_path = DOCS_DIR / "catalog.json"
    if catalog_path.exists():
        with open(catalog_path, encoding="utf-8") as f:
            return json.load(f)
    return {"volcanes": {}, "actualizado": "", "fuente": ""}


def guardar_catalog(catalog: dict):
    """Guarda catalog.json actualizado."""
    catalog_path = DOCS_DIR / "catalog.json"
    catalog_path.write_text(
        json.dumps(catalog, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    print(f"\nCatálogo actualizado: {catalog_path}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    test_mode = "--test" in sys.argv

    print(f"\n{'='*60}")
    print(f"COMET DOWNLOADER — {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"Últimos {MAX_INTERFEROGRAMAS} interferogramas + probabilidad de deformación")
    print(f"{'='*60}\n")

    # 1. Descargar catálogo COMET
    comet_db = cargar_comet_frames()
    if not comet_db:
        print("ERROR: No se pudo descargar el catálogo COMET")
        return 1

    # 2. Mapear volcanes
    print("[2/4] Mapeando volcanes...")
    mapping = mapear_volcanes(comet_db)
    print(f"    {len(mapping)}/{len(NOMBRE_A_COMET)} volcanes encontrados en COMET")

    if test_mode:
        mapping = {k: v for k, v in mapping.items() if k in TEST_VOLCANES}
        print(f"    Modo test: {list(mapping.keys())}")
    print()

    # 3. Procesar volcanes
    print(f"[3/4] Procesando {len(mapping)} volcanes...")
    print("-" * 60)

    catalog = cargar_catalog_existente()
    con_datos = 0
    con_prob = 0

    for i, (nombre, (comet_key, frames)) in enumerate(mapping.items(), 1):
        print(f"[{i}/{len(mapping)}] {nombre}")
        previo = ((catalog.get("volcanes", {}).get(nombre) or {}).get("comet") or {}).get("frame")
        resultado = procesar_volcan_comet(nombre, comet_key, frames, frame_previo=previo)

        if resultado:
            # Merge datos COMET con bloque existente (preserva flags como timeseries:true)
            vol = catalog.setdefault("volcanes", {}).setdefault(nombre, {"nombre": nombre})
            comet_block = vol.setdefault("comet", {})
            comet_block.update(resultado)

            if resultado["interferogramas"]:
                con_datos += 1
            if resultado["prob_deformacion"] is not None:
                con_prob += 1

        print()

    # 4. Re-marcar flags timeseries:true escaneando archivos en disco
    # (defensa contra pérdida del flag por sync de workflow)
    ts_marcados = 0
    for nombre, vol in catalog.get("volcanes", {}).items():
        ts_path = DOCS_DIR / safe_dir_name(nombre) / "timeseries.json"
        if ts_path.exists():
            vol.setdefault("comet", {})["timeseries"] = True
            ts_marcados += 1
    if ts_marcados:
        print(f"  Flags timeseries re-marcados: {ts_marcados} volcanes")

    # 4b. Frescura: fecha de la última adquisición por fuente (ver licsar_common)
    for nombre, vol in catalog.get("volcanes", {}).items():
        ts_path = DOCS_DIR / safe_dir_name(nombre) / "timeseries.json"
        ts_dates = None
        if ts_path.exists():
            try:
                ts_dates = json.loads(ts_path.read_text(encoding="utf-8")).get("dates")
            except (OSError, ValueError) as e:
                print(f"  [frescura] {nombre}: timeseries.json ilegible ({e})")
        vol["frescura"] = calcular_frescura(vol, ts_dates)

    # 5. Guardar catálogo
    print(f"[4/4] Guardando catálogo...")
    catalog["actualizado"] = datetime.now(timezone.utc).isoformat()
    catalog["fuente_comet"] = "COMET VolcanoDB (comet-volcanodb.org)"
    guardar_catalog(catalog)

    # Resumen
    print(f"\n{'='*60}")
    print(f"RESUMEN: {con_datos} con interferogramas | {con_prob} con probabilidad")
    no_match = len(NOMBRE_A_COMET) - len(mapping)
    if no_match > 0:
        no_encontrados = [k for k in NOMBRE_A_COMET if k not in mapping]
        print(f"Sin match COMET ({no_match}): {', '.join(no_encontrados)}")
    print(f"{'='*60}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
