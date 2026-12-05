"""Reproduce las métricas del modelo desplegado (ONNX) sobre la prueba S4 y los desconocidos.
Uso: python evaluar.py            (umbral de config.json)
     python evaluar.py 0          (sin umbral)"""
import csv, io, json, sys, zipfile
from pathlib import Path
import numpy as np
import onnxruntime as ort
from PIL import Image

RAIZ = Path(__file__).resolve().parent
APP = RAIZ / "despliegue/app"
sys.path.insert(0, str(APP))
from preprocesado import preprocesar

cfg = json.loads((APP / "config.json").read_text(encoding="utf-8"))
C, U = cfg["clases"], float(sys.argv[1]) if len(sys.argv) > 1 else cfg["umbral"]
if not (RAIZ / "datos/dataset_colab.zip").exists():
    sys.exit("El dataset no se publica. Copia dataset_colab.zip en la carpeta datos/ para reproducir las métricas.")
z = zipfile.ZipFile(RAIZ / "datos/dataset_colab.zip")
filas = list(csv.DictReader(io.StringIO(z.read("metadata.csv").decode("utf-8"))))
filas = [r for r in filas if r["uso"] == "test" or r["grupo_desconocido"] == "evaluacion"]
s = ort.InferenceSession(str(APP / "modelo.onnx"), providers=["CPUExecutionProvider"])
P = np.array([s.run(None, {s.get_inputs()[0].name: preprocesar(Image.open(io.BytesIO(z.read(r["archivo"]))))[None]})[0][0] for r in filas])
y = np.array([C.index(r["clase"]) if r["clase"] in C else len(C) for r in filas])
f = np.where(P.max(1) >= U, P.argmax(1), len(C))
te = y < len(C)

F1 = []
print(f"Umbral: {U}\n{'clase':14s} precisión  sensib.  F1")
for k, c in enumerate(C):
    vp = ((f == k) & (y == k) & te).sum()
    pr, se = vp / max(((f == k) & te).sum(), 1), vp / ((y == k) & te).sum()
    F1.append(2 * pr * se / max(pr + se, 1e-9))
    print(f"{c:14s} {pr:8.3f} {se:8.3f} {F1[-1]:6.3f}")
print(f"Exactitud: {(f[te] == y[te]).mean():.3f}   F1 macro: {np.mean(F1):.3f}")
print(f"Desconocidos rechazados: {(f[~te] == len(C)).mean():.3f}")
M = np.zeros((len(C) + 1, len(C) + 1), int)
for a, b in zip(y, f):
    M[a, b] += 1
print("Matriz de confusión (filas = real, última = ajeno / no reconocido):")
print(M)
