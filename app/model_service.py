import io
import json
from pathlib import Path

import numpy as np
import tensorflow as tf
from PIL import Image, UnidentifiedImageError

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
VERSIONS = ["v2-khac", "v1-khac", "v0-5lop"]
DEFAULT_VERSION = "v2-khac"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


CLASS_NAMES = read_json(MODELS_DIR / "class_names.json")

models = {}
model_infos = {}
for version in VERSIONS:
    folder = MODELS_DIR / version
    info = read_json(folder / "model_info.json")
    model = tf.keras.models.load_model(folder / "flower_cnn.keras")

    img_size = info["img_size"]
    blank_image = np.zeros((1, img_size[0], img_size[1], 3), dtype="float32")
    model.predict(blank_image, verbose=0)

    models[version] = model
    model_infos[version] = info


def open_image(image_bytes):
    try:
        image = Image.open(io.BytesIO(image_bytes))
        image.load()
    except (UnidentifiedImageError, OSError):
        raise ValueError("Không đọc được ảnh")
    return image.convert("RGB")


def get_confidence(item):
    return item["confidence"]


def predict(image_bytes, version=DEFAULT_VERSION, top_k=3):
    model = models[version]
    img_size = model_infos[version]["img_size"]
    class_names = model_infos[version]["class_names"]

    image = open_image(image_bytes)
    pixels = np.asarray(image, dtype="float32")
    pixels = tf.image.resize(pixels, img_size)
    batch = tf.expand_dims(pixels, axis=0)
    probs = model.predict(batch, verbose=0)[0]

    results = []
    for i in range(len(class_names)):
        results.append({"code": class_names[i], "confidence": round(float(probs[i]), 4)})
    results.sort(key=get_confidence, reverse=True)
    return results[:top_k]


def get_model_info(version=DEFAULT_VERSION):
    return model_infos[version]
