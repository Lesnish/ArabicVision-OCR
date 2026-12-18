"""PaddleOCR inference for a single cropped line."""

import unicodedata
from functools import lru_cache
from threading import Lock

import cv2
import numpy as np
import yaml
from paddle import inference


lock = Lock()


@lru_cache(maxsize=4)
def load(folder):
    config = inference.Config(
        str(folder / "inference.json"), str(folder / "inference.pdiparams")
    )
    config.disable_gpu()
    config.disable_glog_info()
    config.disable_mkldnn()
    config.set_cpu_math_library_num_threads(2)
    model = inference.create_predictor(config)
    chars = (
        [""]
        + yaml.safe_load((folder / "inference.yml").read_text(encoding="utf8"))[
            "PostProcess"
        ]["character_dict"]
        + [" "]
    )
    return model, chars


def recognize(folder, img):
    return scored(folder, img)[0]


def scored(folder, img):
    with lock:
        model, chars = load(folder)
        w = min(3200, int(np.ceil(img.shape[1] * 48 / img.shape[0])))
        batch = np.zeros((1, 3, 48, max(320, w)), dtype=np.float32)
        batch[0, :, :, :w] = cv2.resize(img, (w, 48)).transpose(2, 0, 1) / 127.5 - 1
        model.get_input_handle(model.get_input_names()[0]).copy_from_cpu(batch)
        model.run()
        probs = model.get_output_handle(model.get_output_names()[0]).copy_to_cpu()[0]
        seq = probs.argmax(1)
        keep = [i for i, k in enumerate(seq) if k and (i == 0 or k != seq[i - 1])]
        hyp = "".join(chars[seq[i]] for i in keep)
        confidence = float(probs[keep, seq[keep]].mean()) if keep else 0.0
        return unicodedata.normalize("NFKC", hyp[::-1]).strip(), confidence
