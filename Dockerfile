FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ara fonts-noto-core fonts-dejavu-core libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir 'torch>=2.6,<3' --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r requirements.txt
COPY models.py ./
RUN python models.py
COPY *.py schema.sql index.html ./
COPY sql/ ./sql/
COPY backend/ ./backend/
COPY experiments/ ./experiments/
COPY training/ ./training/
COPY tests/__init__.py tests/test_database.py ./tests/
COPY --from=ui /ui.js /ui.css ./
COPY examples/page.png examples/900.jpg ./examples/
ENV OMP_THREAD_LIMIT=1
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
