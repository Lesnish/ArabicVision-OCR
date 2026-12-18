import subprocess
import unicodedata

import cv2
import numpy as np
from PIL import Image, ImageOps


def read(image, clean=False, line=False):
    im = ImageOps.exif_transpose(image).convert("L")
    if clean:
        _, arr = cv2.threshold(
            np.asarray(im), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )
        im = Image.fromarray(arr)
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "ara", "--psm", "7" if line else "6"],
        input=cv2.imencode(".png", np.asarray(im))[1].tobytes(),
        capture_output=True,
        timeout=45,
        check=True,
    )
    return "".join(
        c for c in result.stdout.decode() if unicodedata.category(c) != "Cf"
    ).strip()
