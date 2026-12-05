"""Ordena, etiqueta y revisa las fotos del dataset del Proyecto Integrador.

Estructura de entrada (una carpeta por sesión y dentro una por producto):

    fotos_crudas/
        S1/
            crema_x/      IMG_0001.JPG ... (20 fotos en el orden de plan_tomas.csv)
            colonia_y/
        S2/ ...
        D1/
            desconocido/  (fotos libres de objetos que NO son tus 5 productos)

Qué hace:
  1. Ordena las fotos de cada carpeta por la hora en que se tomaron (EXIF) y
     les asigna ángulo, distancia, posición, fondo y luz según plan_tomas.csv
     y sesiones.csv.
  2. Endereza la foto según la orientación del iPhone, quita los metadatos EXIF
     (incluida la ubicación GPS) y la guarda como JPEG con un nombre ordenado:
     dataset/<uso>/<clase>/<clase>_<sesion>_<lugar>_<dispositivo>_<toma>.jpg
  3. Revisa la calidad: nitidez, brillo, resolución, casi duplicados y fuga
     entre entrenamiento y prueba.
  4. Escribe dataset/metadata.csv y dataset/reporte_calidad.html.

Uso:
    python organizar_fotos.py --entrada fotos_crudas --salida dataset
"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import io
import shutil
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIC_OK = True
except ImportError:
    HEIC_OK = False

EXTENSIONES = {".jpg", ".jpeg", ".png", ".heic", ".heif"}
CLASE_DESCONOCIDO = "desconocido"


def leer_csv(ruta: Path) -> list[dict]:
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        return [{k.strip(): (v or "").strip() for k, v in fila.items()} for fila in csv.DictReader(f)]


def corto(texto: str) -> str:
    """Convierte un texto en un trozo seguro para nombres de archivo."""
    limpio = "".join(c if c.isalnum() else "_" for c in texto.lower())
    return "_".join(p for p in limpio.split("_") if p) or "x"


def datos_exif(img: Image.Image) -> tuple[str, str]:
    exif = img.getexif()
    fecha = exif.get_ifd(0x8769).get(36867) or exif.get(306) or ""
    modelo = exif.get(272) or ""
    return str(fecha).strip(), str(modelo).strip()


def metricas(img: Image.Image) -> dict:
    gris = img.convert("L")
    gris.thumbnail((800, 800))
    a = np.asarray(gris, dtype=np.float32)
    lap = -4 * a[1:-1, 1:-1] + a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:]
    pequena = np.asarray(img.convert("L").resize((9, 8), Image.Resampling.LANCZOS), dtype=np.int16)
    dhash = int("".join("1" if b else "0" for b in (pequena[:, 1:] > pequena[:, :-1]).flatten()), 2)
    return {
        "nitidez": float(lap.var()),
        "brillo": float(a.mean()),
        "quemado": float((a >= 250).mean()),
        "dhash": dhash,
    }


def miniatura(img: Image.Image, lado: int = 180) -> str:
    m = img.convert("RGB")
    m.thumbnail((lado, lado))
    buf = io.BytesIO()
    m.save(buf, "JPEG", quality=70)
    return base64.b64encode(buf.getvalue()).decode()


def main() -> int:
    aqui = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--entrada", type=Path, default=aqui / "fotos_crudas")
    p.add_argument("--salida", type=Path, default=aqui / "dataset")
    p.add_argument("--plan", type=Path, default=aqui / "plan_tomas.csv")
    p.add_argument("--sesiones", type=Path, default=aqui / "sesiones.csv")
    p.add_argument("--lado-max", type=int, default=1600, help="lado mayor de la foto guardada (0 = sin reducir)")
    p.add_argument("--nitidez-min", type=float, default=60.0, help="nitidez mínima absoluta")
    p.add_argument("--dup-dist", type=int, default=5, help="distancia dHash para considerar casi duplicado")
    p.add_argument("--sobrescribir", action="store_true", help="borra la carpeta de salida si ya existe")
    p.add_argument("--sin-plan", action="store_true",
                   help="las fotos no siguen el orden de plan_tomas.csv: no asigna ángulo, distancia ni posición")
    a = p.parse_args()

    entrada, salida = a.entrada.resolve(), a.salida.resolve()
    if not entrada.is_dir():
        print(f"No existe la carpeta de entrada: {entrada}")
        return 1
    if salida == entrada or entrada.is_relative_to(salida):
        print("La carpeta de salida no puede ser ni contener a la de entrada.")
        return 1
    if salida.exists() and any(salida.iterdir()):
        if not a.sobrescribir:
            print(f"La carpeta {salida} ya tiene archivos. Usa --sobrescribir para regenerarla.")
            return 1
        shutil.rmtree(salida)

    plan = [] if a.sin_plan else leer_csv(a.plan)
    sesiones = {s["sesion"]: s for s in leer_csv(a.sesiones)}
    avisos_carpeta: list[str] = []
    registros: list[dict] = []

    for dir_sesion in sorted(d for d in entrada.iterdir() if d.is_dir()):
        sesion = dir_sesion.name
        info = sesiones.get(sesion)
        if info is None:
            avisos_carpeta.append(f"{sesion}: no está en sesiones.csv; se omitió la carpeta.")
            continue
        for dir_clase in sorted(d for d in dir_sesion.iterdir() if d.is_dir()):
            clase = corto(dir_clase.name)
            es_desconocido = clase == CLASE_DESCONOCIDO
            uso = "desconocidos" if es_desconocido else info["uso"]
            fotos = []
            for f in dir_clase.iterdir():
                if f.suffix.lower() not in EXTENSIONES:
                    continue
                if f.suffix.lower() in {".heic", ".heif"} and not HEIC_OK:
                    avisos_carpeta.append(f"{sesion}/{dir_clase.name}/{f.name}: es HEIC; instala pillow-heif.")
                    continue
                with Image.open(f) as img:
                    fecha, modelo = datos_exif(img)
                fotos.append((fecha, f.name, f, modelo))
            fotos.sort(key=lambda t: (t[0] == "", t[0], t[1]))

            if plan and not es_desconocido and len(fotos) != len(plan):
                avisos_carpeta.append(
                    f"{sesion}/{dir_clase.name}: hay {len(fotos)} fotos y el plan tiene {len(plan)}. "
                    "Las etiquetas pueden estar corridas; revisa las miniaturas."
                )
            for i, (fecha, _, ruta, modelo) in enumerate(fotos):
                toma = plan[i] if (not es_desconocido and i < len(plan)) else {}
                bloque = toma.get("bloque", "")
                with Image.open(ruta) as img:
                    img = ImageOps.exif_transpose(img).convert("RGB")
                    ancho, alto = img.size
                    m = metricas(img)
                    thumb = miniatura(img)
                    if a.lado_max and max(img.size) > a.lado_max:
                        img.thumbnail((a.lado_max, a.lado_max), Image.Resampling.LANCZOS)
                    dispositivo = corto(modelo) if modelo else "sin_exif"
                    nombre = f"{clase}_{sesion}_{corto(info['lugar'])}_{dispositivo}_{i + 1:03d}.jpg"
                    destino = salida / uso / clase / nombre
                    destino.parent.mkdir(parents=True, exist_ok=True)
                    img.save(destino, "JPEG", quality=95)  # sin EXIF: no se guarda la ubicación GPS
                registros.append({
                    "archivo": destino.relative_to(salida).as_posix(),
                    "clase": clase,
                    "sesion": sesion,
                    "uso": uso,
                    "toma": toma.get("toma", ""),
                    "angulo": toma.get("angulo", ""),
                    "distancia": toma.get("distancia", ""),
                    "posicion": toma.get("posicion", ""),
                    "fondo": info.get(f"fondo_{bloque}", "") if bloque else info.get("fondo_A", ""),
                    "luz": toma.get("luz_extra") or info.get("luz", ""),
                    "lugar": info.get("lugar", ""),
                    "dispositivo": modelo or "sin EXIF",
                    "fecha": fecha,
                    "ancho": ancho,
                    "alto": alto,
                    "nitidez": round(m["nitidez"], 1),
                    "brillo": round(m["brillo"], 1),
                    "quemado_pct": round(100 * m["quemado"], 1),
                    "alertas": [],
                    "original": ruta.relative_to(entrada).as_posix(),
                    "_dhash": m["dhash"],
                    "_thumb": thumb,
                    "_carpeta": f"{sesion}/{clase}",
                })

    if not registros:
        print("No se encontraron fotos. Revisa la estructura fotos_crudas/<sesion>/<producto>/.")
        for aviso in avisos_carpeta:
            print("  -", aviso)
        return 1

    # --- Revisión de calidad -------------------------------------------------
    nitidez_por_carpeta = defaultdict(list)
    for r in registros:
        nitidez_por_carpeta[r["_carpeta"]].append(r["nitidez"])
    for r in registros:
        mediana = statistics.median(nitidez_por_carpeta[r["_carpeta"]])
        if r["nitidez"] < max(a.nitidez_min, 0.35 * mediana):
            r["alertas"].append(f"borrosa (nitidez {r['nitidez']:.0f}, mediana de la carpeta {mediana:.0f})")
        if r["brillo"] < 60:
            r["alertas"].append("muy oscura")
        if r["brillo"] > 200 or r["quemado_pct"] > 15:
            r["alertas"].append("sobreexpuesta / reflejo fuerte")
        if min(r["ancho"], r["alto"]) < 1000:
            r["alertas"].append(f"resolución baja ({r['ancho']}x{r['alto']})")
        if not r["fecha"]:
            r["alertas"].append("sin fecha EXIF: el orden puede ser incorrecto")

    for i, r1 in enumerate(registros):
        for r2 in registros[i + 1:]:
            if r1["clase"] != r2["clase"] and CLASE_DESCONOCIDO not in (r1["clase"], r2["clase"]):
                continue
            if bin(r1["_dhash"] ^ r2["_dhash"]).count("1") > a.dup_dist:
                continue
            if {r1["uso"], r2["uso"]} == {"trainval", "test"}:
                for x, y in ((r1, r2), (r2, r1)):
                    x["alertas"].append(f"FUGA: casi igual a {Path(y['archivo']).name} ({y['uso']})")
            else:
                r2["alertas"].append(f"casi duplicada de {Path(r1['archivo']).name}")

    # --- metadata.csv --------------------------------------------------------
    columnas = [k for k in registros[0] if not k.startswith("_")]
    with open(salida / "metadata.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=columnas, extrasaction="ignore")
        w.writeheader()
        for r in registros:
            w.writerow({**r, "alertas": " | ".join(r["alertas"])})

    # --- reporte_calidad.html ------------------------------------------------
    clases = sorted({r["clase"] for r in registros})
    ses = sorted({r["sesion"] for r in registros})
    conteo = Counter((r["clase"], r["sesion"]) for r in registros)
    usos = Counter((r["clase"], r["uso"]) for r in registros)
    con_alerta = [r for r in registros if r["alertas"]]
    e = html.escape

    filas_conteo = "".join(
        "<tr><th>" + e(c) + "</th>"
        + "".join(f"<td>{conteo.get((c, s), 0)}</td>" for s in ses)
        + f"<td>{usos.get((c, 'trainval'), 0)}</td><td>{usos.get((c, 'test'), 0)}</td>"
        + f"<td>{usos.get((c, 'desconocidos'), 0)}</td><td><b>{sum(conteo.get((c, s), 0) for s in ses)}</b></td></tr>"
        for c in clases
    )
    avisos_html = "".join(f"<li>{e(x)}</li>" for x in avisos_carpeta) or "<li>Sin avisos.</li>"
    alertas_html = "".join(
        f"<li><b>{e(r['archivo'])}</b> (original {e(r['original'])}): {e('; '.join(r['alertas']))}</li>"
        for r in con_alerta
    ) or "<li>Ninguna foto con alertas.</li>"

    galeria = []
    for c in clases:
        for s in ses:
            grupo = [r for r in registros if r["clase"] == c and r["sesion"] == s]
            if not grupo:
                continue
            tarjetas = "".join(
                f"<figure class='{'mal' if r['alertas'] else ''}' title='{e('; '.join(r['alertas']) or 'OK')}'>"
                f"<img src='data:image/jpeg;base64,{r['_thumb']}' alt=''>"
                f"<figcaption>{e(r['toma'] or Path(r['archivo']).stem[-3:])} · {e(r['angulo'] or '-')}<br>"
                f"{e(r['distancia'] or '-')} · {e(r['posicion'] or '-')}<br>{e(r['fondo'])}</figcaption></figure>"
                for r in grupo
            )
            galeria.append(f"<h3>{e(c)} — {e(s)} ({len(grupo)} fotos)</h3><div class='grid'>{tarjetas}</div>")

    pagina = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Reporte de calidad</title>
<style>
body{{font-family:system-ui,sans-serif;margin:16px;background:#fafafa;color:#222}}
table{{border-collapse:collapse;margin:8px 0}} td,th{{border:1px solid #ccc;padding:4px 8px;text-align:center}}
.grid{{display:flex;flex-wrap:wrap;gap:8px}} figure{{margin:0;width:180px;font-size:12px;border:3px solid #2e7d32;background:#fff}}
figure.mal{{border-color:#c62828}} figure img{{width:100%;display:block}} figcaption{{padding:4px}}
</style></head><body>
<h1>Reporte de calidad del dataset</h1>
<p>{len(registros)} fotos · {len(con_alerta)} con alertas. Borde verde = OK, borde rojo = revisar
(pasa el cursor sobre la foto para ver el motivo).</p>
<h2>Conteo por producto</h2>
<table><tr><th>Producto</th>{''.join(f'<th>{e(s)}</th>' for s in ses)}<th>trainval</th><th>test</th><th>desconocidos</th><th>Total</th></tr>
{filas_conteo}</table>
<h2>Avisos por carpeta</h2><ul>{avisos_html}</ul>
<h2>Fotos con alertas</h2><ul>{alertas_html}</ul>
<h2>Miniaturas (revisa que ángulo y distancia coincidan con la foto)</h2>
{''.join(galeria)}
</body></html>"""
    (salida / "reporte_calidad.html").write_text(pagina, encoding="utf-8")

    print(f"Listo: {len(registros)} fotos procesadas en {salida}")
    print(f"  - {len(con_alerta)} con alertas, {len(avisos_carpeta)} avisos de carpeta")
    print(f"  - Abre {salida / 'reporte_calidad.html'} para revisarlas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
