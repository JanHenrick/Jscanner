FROM python:3.11-slim

# System dependencies:
# - tesseract-ocr: text recognition for image -> word/excel
# - libreoffice-writer/calc: headless conversion for word/excel <-> pdf
# - libgl1 / libglib2.0-0: required by opencv-python-headless at runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libreoffice-writer \
    libreoffice-calc \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1

EXPOSE 8080

# Railway provides $PORT at runtime; default to 8080 for local docker run
CMD gunicorn --bind 0.0.0.0:${PORT:-8080} --workers 2 --timeout 120 app:app
