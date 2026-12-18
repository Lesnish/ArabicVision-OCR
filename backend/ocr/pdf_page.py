"""One isolated process per PDF to bound native parser lifetime."""

import sys
import resource
import io
import math
import pypdfium2 as pdf


def render(raw, index):
    with pdf.PdfDocument(raw) as doc:
        if not 0 <= index < len(doc):
            raise ValueError("Invalid page")
        page = doc[index]
        w, h = page.get_size()
        if not (1 <= w <= 30000 and 1 <= h <= 30000):
            raise ValueError("Invalid dimensions")
        scale = min(3, 3500 / max(w, h), math.sqrt(7000000 / (w * h)))
        image = page.render(scale=scale).to_pil().convert("RGB")
        buf = io.BytesIO()
        image.save(buf, "JPEG", quality=92)
        return len(doc), buf.getvalue()


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    count, data = render(sys.stdin.buffer.read(8000001), int(sys.argv[1]) - 1)
    sys.stdout.buffer.write(count.to_bytes(4, "big") + data)
