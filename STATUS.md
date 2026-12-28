# STATUS: LiCSAR-v1

## 0. Cierre S1 LiCSAR: frescura de datos (2026-12-28)

Sesión 2026-12-13 a 2026-12-28, rama `claude/frescura-dashboard` fusionada en main por el PR #10
(commit `53e3b91`, aprobado por Nicolás el 2026-12-20).

### a. Todo en una pantalla

| Qué | Estado | Evidencia |
|---|---|---|
| Frescura en el dashboard: portada abre en resumen con conteo al día / con atraso / sin datos recientes, chip de antigüedad en la lista, columnas "Último ifg" y "Serie", aviso en la ficha | Terminado y publicado | PR #10, `docs/index.html`; días calculados en el navegador |
| Bloque `frescura` en `catalog.json` (`licsar_common.calcular_frescura`) | Terminado | `docs/SCHEMA.md`, tests `tests/test_frescura.py` |
| Elección del frame COMET por última adquisición más reciente (antes: el de mayor tamaño) | Terminado | Run manual 2026-12-20: al día 10 a 16, sin datos recientes 19 a 13 (umbrales 30 y 120 días) |
| `timeseries_downloader` ya no pisa `comet.frame` (usa `comet.frame_serie`) | Terminado | `timeseries_downloader.py` |
| Commit diario honesto ("N volcanes con pares nuevos" / "sin pares nuevos") | Terminado y funcionando | Del 20 al 28-12: pares nuevos solo el 22-12 (6 volcanes) y el 24-12 (8) |
| Issue automático por frame con más de 90 días sin pares (etiqueta `frame-atrasado`), se cierra solo | Terminado | Issues #11 a #19 abiertos el 2026-12-20 |
| Pruebas | 37 pasan | `pytest -q`, 2026-12-28 |
| Pipeline | Verde y produciendo | Último run `success` 2026-12-28 17:18 UTC, último commit de datos 17:59 UTC |
| Paquetes temporales de git (`.git/objects/pack/tmp_pack_*`, 76 MB) | Borrados el 2026-12-20 | `git count-objects`: garbage 0 |

### b. Decisiones que espera Nicolás

| # | Pregunta | Opciones | Recomendación |
|---|---|---|---|
| 1 | Imágenes COMET huérfanas: 2.438 JPG (137 MB) que ya no están en el catálogo y crecen a diario (planteada 2026-12-20) | a) que `comet_downloader` borre lo que sale del catálogo; b) dejarlo | a), en rama con PR. No achica el historial de git, solo frena el crecimiento |
| 2 | Issues #1 a #9 ("Fallo en sincronización", junio-julio 2026) siguen abiertos | cerrarlos con comentario / dejarlos | Cerrarlos: el pipeline corre verde desde entonces |
| 3 | Quitar el worktree `vibrant-rosalind-42c6f1` (0,21 GB) | quitar / dejar | Quitar: rama fusionada, `git cherry` en 0 |

### c. Lo aprendido

- Un volcán aparece en 2 a 4 frames Sentinel-1 y COMET los procesa a ritmos muy distintos. Elegir el de más historia dejó a San José retrocediendo de un frame al 04-09 a otro detenido en mayo. Regla: para monitoreo se elige por la **fecha del último par**; el `mtime` del catálogo COMET no sirve (Calbuco tenía un frame modificado el 5-12 con último par de mayo).
- Un número de días guardado en un JSON envejece en silencio (`comet.resumen.dias_latencia`). Las antigüedades se calculan al mostrarlas.
- Regla general del workspace, ya escrita: workflow verde no prueba que produzca. Aquí se confirmó: "42/43 volcanes COMET" salía todos los días sin datos nuevos.
- Qué trabó: la copia local estaba en junio y el primer diagnóstico salió falso hasta consultar `origin/main`. Evitarlo: medir siempre sobre el remoto (ya es regla).

### d. Problemas abiertos e hipótesis

- **CONFIRMADO** (2026-12-20, listados COMET): Villarrica y Quetrupillán no tienen frames con pares posteriores a junio 2026 (issue #16); el retraso es de COMET-LiCS.
- **CONFIRMADO**: Melimoyu, Mentolat, Cay y Maca tienen la serie LiCSBAS detenida en 2021 aunque sus interferogramas son recientes.
- **SOSPECHA**: el frame de la serie temporal sigue a `comet.frame`; con el cambio de frame, algunas series podrían quedar más cortas. Revisar el próximo lunes de series.

### e. Cerrado, no rehacer

- "El atraso es todo de COMET": descartado. 25 volcanes cambiaron a un frame más reciente en el run del 2026-12-20.
- Pendientes del bloque anterior: GitHub Pages activado (sitio público funcionando). Los 4 volcanes del norte sin DESC siguen sin datos recientes: ahora usan el frame 054D, detenido en febrero (issue #14).

### f. Prompt para la próxima sesión

```
Título: S2 LiCSAR: limpieza de imágenes huérfanas y revisión de frames atrasados
Carpeta: C:\Users\nmend\OneDrive\Escritorio\claude\Automatizacion web\Automatizacion web\LiCSAR-v1
Traspaso: C:\Users\nmend\OneDrive\Escritorio\claude\Automatizacion web\Automatizacion web\LiCSAR-v1\STATUS.md (bloque 0)
1. /retomar. Haz git fetch y mide sobre origin/main (la copia local de main está en junio).
2. Verifica: último run de licsar.yml verde Y último commit "auto:" de hoy; issues frame-atrasado abiertos.
3. Lee docs/SCHEMA.md (bloque frescura y elección de frame).
4. Decisiones 1 a 3 del bloque 0b: espera la respuesta de Nicolás antes de tocar nada.
5. Si aprueba la 1: rama nueva desde origin/main; comet_downloader borra los JPG de comet/ y probmap/
   que no están en el catálogo; test primero; PR.
Listo cuando: PR con tests verdes y el primer run posterior sin errores.
Reglas: git add por archivo; sin citas de Nicolás en git; rutas absolutas; nada de guiones largos.
Otras sesiones: S1 Workspace (limpieza de disco) revisó este proyecto el 2026-12-28.
```

---

## 0-prev. Estado al 2026-04-13 (histórico)

Pipeline completo funcionando. 43/43 volcanes con datos InSAR en el dashboard.

## Objetivo
Dashboard de deformación InSAR para 43 volcanes chilenos usando frames públicos del portal COMET/JASMIN.

## Completado
- `frame_finder.py` — descubre frames LiCSAR via ASF API + JASMIN, guarda frame_id real
- `licsar_downloader.py` — descarga PNG thumbnails (geo.unw.png + geo.cc.png) desde CEDA/JASMIN
- `.github/workflows/licsar.yml` — frame_finder lunes 06:00 UTC, downloader lun+jue 08:00 UTC
- `docs/index.html` — sidebar por zona, panel detalle, guía InSAR, zoom modal
- `datos/frames_volcanes.json` — catálogo de tracks para los 43 volcanes
- `docs/licsar/catalog.json` — índice de disponibilidad con rutas a PNGs
- 170 PNGs descargados (43 volcanes × ASC+DESC × unw+coh)

## Bugs corregidos (sesión 2026-04-13)
- ASF API: WKT usaba `+` en lugar de espacio → error 400
- ASF API: respuesta envuelta en `[[...]]`, campos `relativeOrbit`/`granuleName`
- frame_finder: no guardaba `frame_id` en el JSON → downloader saltaba todo
- JASMIN: pares de interferogramas sin `/` final en HTML → regex fallaba
- URLs de PNGs: cada frame tiene su propia base URL en CEDA o LiCSAR_products.public

## Pendiente menor
- GitHub Pages: activar en Settings → Pages → main/docs (para URL pública)
- 4 volcanes del norte (Taapaca, Parinacota, Guallatiri, Isluga) sin DESC:
  track 054D existe en JASMIN pero sin interferogramas disponibles

## Arquitectura
```
datos/frames_volcanes.json       ← generado por frame_finder.py
datos/frames_volcanes.csv        ← resumen tabular
docs/licsar/{Volcan}/
    asc_unw.png / asc_coh.png   ← fase + coherencia ascendente
    desc_unw.png / desc_coh.png ← fase + coherencia descendente
docs/licsar/catalog.json         ← índice de disponibilidad
docs/index.html                  ← dashboard web
```

## Notas técnicas
- JASMIN portal accesible sin auth desde GitHub Actions
- PNGs servidos desde CEDA (data.ceda.ac.uk) o LiCSAR_products.public según el frame
- URLs de PNGs extraídas del listing de cada par (no construidas a mano)
- 8 volcanes prioritarios × 2 dirs × 2 PNGs ≈ 32-64 MB total
- Decorrelación alta en volcanes del sur (vegetación/nieve)
- Dashboard requiere servidor HTTP (no funciona con file://) → `python -m http.server 8765`
