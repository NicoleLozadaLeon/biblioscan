"""Lambda con Function URL: sirve la página (GET /) y reconoce fotos (POST /predecir)."""
import base64
import io
import json
import os
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

from preprocesado import preprocesar

AQUI = Path(__file__).resolve().parent
CONFIG = json.loads((AQUI / "config.json").read_text(encoding="utf-8"))
FICHAS = json.loads((AQUI / "fichas.json").read_text(encoding="utf-8"))
PAGINA = (AQUI / "index.html").read_text(encoding="utf-8")
CLASES = CONFIG["clases"]
UMBRAL = float(os.environ.get("UMBRAL", "0.95"))
Image.MAX_IMAGE_PIXELS = 30_000_000

SESION = ort.InferenceSession(str(AQUI / "modelo.onnx"), providers=["CPUExecutionProvider"])
ENTRADA = SESION.get_inputs()[0].name


def respuesta(estado, cuerpo, tipo="application/json"):
    if tipo == "application/json":
        cuerpo = json.dumps(cuerpo, ensure_ascii=False)
    return {"statusCode": estado, "headers": {"content-type": tipo + "; charset=utf-8", "cache-control": "no-store"}, "body": cuerpo}


def predecir(datos: bytes) -> dict:
    t0 = time.perf_counter()
    x = preprocesar(Image.open(io.BytesIO(datos)))
    p = SESION.run(None, {ENTRADA: x[None]})[0][0]
    i = int(np.argmax(p))
    confianza = float(p[i])
    reconocido = confianza >= UMBRAL
    return {
        "reconocido": reconocido,
        "clase": CLASES[i] if reconocido else None,
        "confianza": confianza,
        "umbral": UMBRAL,
        "ficha": FICHAS[CLASES[i]] if reconocido else None,
        "ms_servidor": round((time.perf_counter() - t0) * 1000, 1),
    }


def lambda_handler(event, context):
    http = event.get("requestContext", {}).get("http", {})
    metodo, ruta = http.get("method", "GET"), event.get("rawPath", "/")
    if metodo == "GET" and ruta == "/":
        return respuesta(200, PAGINA, "text/html")
    if metodo == "GET" and ruta == "/salud":
        return respuesta(200, {"ok": True})
    if metodo == "POST" and ruta == "/predecir":
        cuerpo = event.get("body") or ""
        try:
            datos = base64.b64decode(cuerpo) if event.get("isBase64Encoded") else cuerpo.encode("latin-1")
            return respuesta(200, predecir(datos))
        except Exception as e:  # imagen ilegible o vacía
            print("error:", repr(e))
            return respuesta(400, {"error": "No se pudo leer la imagen."})
    return respuesta(404, {"error": "No existe."})
