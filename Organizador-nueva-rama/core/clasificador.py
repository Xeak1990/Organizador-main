import os
import re
import torch
from PIL import Image, ImageOps
import numpy as np

# CATEGORÍAS DEFINIDAS PARA CLASIFICACIÓN
categorias_texto_simple = ["factura", "curriculum", "tarea", "articulo", "otro"]
categorias_imagen_simple = ["documento", "persona", "paisaje", "otro"]

# VARIABLES GLOBALES (SE CARGAN UNA VEZ)
_clasificador_texto = None
_clip_model = None
_clip_processor = None

# FUNCIÓN: CARGAR MODELO DE TEXTO BART 
def get_text_classifier():
    """
    Carga el modelo BART solo una vez y lo reutiliza.
    Usa GPU si está disponible para acelerar inferencia.
    """
    global _clasificador_texto
    if _clasificador_texto is None:
        from transformers import pipeline
        device = 0 if torch.cuda.is_available() else -1  # GPU si hay
        _clasificador_texto = pipeline(
            "zero-shot-classification",
            model="facebook/bart-large-mnli",
            device=device
        )
    return _clasificador_texto

# FUNCIÓN: CARGAR MODELO DE IMAGEN CLIP 
def get_clip_models():
    """
    Carga CLIP (modelo y procesador) una sola vez.
    Usa half precision (float16) y GPU si está disponible.
    """
    global _clip_model, _clip_processor
    if _clip_model is None or _clip_processor is None:
        from transformers import CLIPProcessor, CLIPModel

        _clip_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
        _clip_processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")

        if torch.cuda.is_available():
            _clip_model = _clip_model.to(torch.device("cuda")).half()
        else:
            _clip_model = _clip_model.to(torch.device("cpu"))

        _clip_model.eval()  # Desactiva dropout → más rápido y estable
    return _clip_model, _clip_processor

# CLASIFICACIÓN DE ARCHIVOS DE TEXTO
def clasificar_texto(ruta):
    """
    Clasifica un archivo de texto, PDF o DOCX según su contenido.
    Incluye limpieza de texto y lectura parcial para velocidad.
    """
    nombre_archivo = os.path.basename(ruta).lower()
    ext = os.path.splitext(ruta)[1].lower()
    texto = nombre_archivo

    # LECTURA OPTIMIZADA SEGÚN EXTENSIÓN
    try:
        if ext == ".txt":
            with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
                texto = f.read(400)
        elif ext == ".pdf":
            import PyPDF2
            with open(ruta, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                texto = "".join(
                    [p.extract_text() or "" for p in reader.pages[:2]]
                )[:600]
        elif ext == ".docx":
            import docx
            doc = docx.Document(ruta)
            texto = " ".join(p.text for p in doc.paragraphs[:20])
    except Exception:
        pass

    # LIMPIEZA DE TEXTO (quita saltos, símbolos repetidos, etc.)
    texto = re.sub(r"\s+", " ", texto).strip()[:500]
    if not texto:
        texto = nombre_archivo

    # CLASIFICACIÓN
    clasificador = get_text_classifier()
    categorias = categorias_texto_simple

    try:
        resultado = clasificador(texto, categorias, multi_label=False)
        return resultado["labels"][0]
    except Exception:
        return "otro"
    
# CLASIFICACIÓN DE ARCHIVOS DE IMAGEN
def clasificar_imagen(ruta):
    """
    Clasifica una imagen combinando heurísticas rápidas (nombre de archivo)
    y modelo CLIP solo si es necesario.
    """
    nombre_archivo = os.path.basename(ruta).lower()

    # HEURÍSTICAS RÁPIDAS POR NOMBRE (saltan CLIP si hay coincidencia)
    if any(p in nombre_archivo for p in ["captura", "pantalla", "screenshot"]):
        return "documento"
    if any(p in nombre_archivo for p in ["foto", "selfie", "persona", "retrato"]):
        return "persona"
    if any(p in nombre_archivo for p in ["paisaje", "vista", "naturaleza"]):
        return "paisaje"

    # CLASIFICACIÓN CON CLIP (solo si es necesario)
    try:
        clip_model, clip_processor = get_clip_models()

        # Apertura y redimensionado rápido
        image = Image.open(ruta).convert("RGB")
        image = ImageOps.contain(image, (224, 224))

        # Preprocesamiento
        inputs = clip_processor(
            text=categorias_imagen_simple,
            images=image,
            return_tensors="pt",
            padding=True
        )

        # Mueve tensores a GPU si está disponible
        if torch.cuda.is_available():
            inputs = {k: v.to("cuda").half() for k, v in inputs.items()}

        # Inference sin gradientes (más rápido)
        with torch.no_grad():
            outputs = clip_model(**inputs)
            probs = outputs.logits_per_image.softmax(dim=1)

        return categorias_imagen_simple[probs.argmax().item()]
    except Exception:
        return "otro"
