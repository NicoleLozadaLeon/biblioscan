"""Preprocesamiento común al entrenamiento y al servidor (Lambda). No cambiar uno sin el otro."""
import numpy as np
from PIL import Image, ImageOps

LADO = 224


def preprocesar(img: Image.Image) -> np.ndarray:
    """Endereza, rellena a cuadrado (sin deformar) y devuelve float32 224x224x3 en rango 0-255."""
    img = ImageOps.exif_transpose(img).convert("RGB")
    img = ImageOps.pad(img, (LADO, LADO), method=Image.Resampling.BILINEAR, color=(0, 0, 0))
    return np.asarray(img, dtype=np.float32)
