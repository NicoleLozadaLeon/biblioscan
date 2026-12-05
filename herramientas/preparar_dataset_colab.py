"""Reduce las fotos a 512 px, asigna los grupos de desconocidos y crea datos/dataset_colab.zip.
Uso: python herramientas/preparar_dataset_colab.py <carpeta_dataset_de_organizar_fotos>"""
import csv, io, sys, zipfile
from pathlib import Path
from PIL import Image

RAIZ = Path(__file__).resolve().parents[1]
D = Path(sys.argv[1])
# número de archivo del iPhone -> objeto desconocido (anotado a mano)
OBJ = {"botella_negra": [(4989, 4991), (5019, 5026), (5098, 5102)], "frasco_vidrio": [(4992, 4994), (5027, 5030), (5087, 5090)],
       "locion": [(4995, 4997), (5031, 5035), (5071, 5079)], "cuaderno": [(4998, 5003), (5036, 5042), (5091, 5097)],
       "botella_plastica": [(5004, 5007)], "caja_perfume": [(5008, 5018), (5080, 5086)], "otro_libro": [(5043, 5070)]}
UMBRAL = {"locion", "cuaderno", "caja_perfume"}

filas = list(csv.DictReader(open(D / "metadata.csv", encoding="utf-8-sig")))
(RAIZ / "datos").mkdir(exist_ok=True)
with zipfile.ZipFile(RAIZ / "datos/dataset_colab.zip", "w") as z:
    for r in filas:
        r["objeto_desconocido"] = r["grupo_desconocido"] = ""
        if r["uso"] == "desconocidos":
            n = int(Path(r["original"]).stem.split("_")[1])
            (r["objeto_desconocido"],) = [k for k, rs in OBJ.items() if any(a <= n <= b for a, b in rs)]
            r["grupo_desconocido"] = "umbral" if r["objeto_desconocido"] in UMBRAL else "evaluacion"
        im = Image.open(D / r["archivo"]); im.thumbnail((512, 512), Image.Resampling.LANCZOS)
        b = io.BytesIO(); im.save(b, "JPEG", quality=92); z.writestr(r["archivo"], b.getvalue())
    s = io.StringIO(); w = csv.DictWriter(s, fieldnames=filas[0].keys()); w.writeheader(); w.writerows(filas)
    z.writestr("metadata.csv", s.getvalue())
    for f in ["preprocesado.py", "fichas.json"]:
        z.write(RAIZ / "despliegue/app" / f, f)
print(len(filas), "fotos empaquetadas")
