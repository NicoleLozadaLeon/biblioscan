# BiblioScan

Aplicación web que reconoce, a partir de una foto, 5 objetos de una biblioteca y muestra su ficha.
Proyecto final de Visión por Computadora. Autora: Nicole Lozada León. Docente: Ing. Pedro Campos Poveda.

**Aplicación desplegada:** https://ofpccvionj7owo7xxo3umqfnd40jbxkm.lambda-url.us-east-1.on.aws/  
**Repositorio:** https://github.com/NicoleLozadaLeon/biblioscan

Objetos: *Destierro*, *Corazón de príncipe*, calculadora científica, perforadora y engrampadora.

## Resultados (prueba S4, 104 fotos)

| Medida | Sin umbral | Umbral 0,95 |
|---|---|---|
| Exactitud | 90,4 % | 75,0 % |
| F1 macro | 0,908 | 0,838 |
| Objetos ajenos rechazados (58) | - | 93,1 % |

Tiempo de respuesta desde el teléfono: 0,55 s en promedio (una medición por objeto).

## Estructura

| Carpeta o archivo | Contenido |
|---|---|
| `despliegue/` | Aplicación (página, función Lambda, modelo ONNX, base de fichas) y scripts de AWS |
| `entrenamiento/` | Notebook de entrenamiento, su versión ejecutada y la evaluación final con umbral 0,95 |
| `documentos/` | Informe de investigación, informe ejecutivo y presentación |
| `modelos/` | Pesos de Keras del modelo elegido |
| `resultados/` | Curvas, matrices, comparación y errores |
| `herramientas/` | Captura y organización de fotos |
| `evaluar.py`, `servidor_local.py` | Reproducir métricas y probar en la PC |

## Datos

El dataset (576 fotos propias) **no se publica** por considerarse información sensible, según lo consultado con el docente.
`evaluar.py` y el entrenamiento necesitan `dataset_colab.zip`, disponible a pedido. La aplicación funciona sin él.

## Ejecutar en la PC (Python 3.10 o superior)

```
pip install -r requirements.txt
python servidor_local.py
python evaluar.py        # requiere datos/dataset_colab.zip
```

Abrir http://127.0.0.1:8000. Con `localhost` la cámara funciona en la PC; desde otro teléfono se necesita HTTPS (AWS).

## Entrenar de nuevo (Google Colab)

1. Subir `dataset_colab.zip` (no incluido) a la raíz de Google Drive.
2. Abrir `entrenamiento/entrenamiento.ipynb`, elegir GPU T4 y ejecutar todo.
3. Los resultados quedan en `resultados_biblioteca/` en Drive. Copiar `modelo.onnx` a `despliegue/app/` y revisar `config.json`.

Con otra versión de las librerías o de la GPU las cifras pueden variar ligeramente.
`entrenamiento_ejecutado.ipynb` es la corrida original. En ella el umbral era 0,97; la regla que da 0,95
se agregó después como última celda del notebook.

## Evaluación final

`entrenamiento/evaluacion_final.ipynb` evalúa en Colab el mismo `modelo.onnx` desplegado con el umbral 0,95: métricas,
matriz de confusión y resultados por condición (en la mano, luz y nitidez). No necesita GPU.

## Desplegar en AWS

En AWS CloudShell (región us-east-1), subir la carpeta `despliegue` comprimida y ejecutar:

```
cd despliegue && bash desplegar.sh
```

El script crea un bucket S3, un rol, una función Lambda y una URL pública HTTPS. `bash borrar.sh` los elimina.

## Datos, privacidad y licencias

- Fotos propias tomadas con un iPhone 17 Pro Max. Se eliminaron los metadatos EXIF, incluida la ubicación.
- Las fotos muestran objetos y, en algunas, manos o partes del cuerpo; la aplicación no guarda las fotos que recibe.
- Las portadas y los textos de contraportada pertenecen a sus autores y editoriales; se usan solo con fines académicos.
- Modelos preentrenados: EfficientNetB0 y MobileNetV3 (Keras Applications), DINOv2 (Meta AI). Revisar sus licencias antes de un uso comercial.
- Los códigos de inventario, y los plazos y normas de los útiles, son propuestos para el prototipo.
- Parte del código se desarrolló con ayuda de un asistente de inteligencia artificial (Claude).
