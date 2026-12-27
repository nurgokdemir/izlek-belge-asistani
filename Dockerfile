FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OMP_THREAD_LIMIT=1 \
    TESSDATA_PREFIX=/app/models

WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates tesseract-ocr tesseract-ocr-eng tesseract-ocr-tur \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY izlek/ ./izlek/
COPY examples/ ./examples/
COPY models/ ./models/

# Keep code and models owned by root. The server only needs read access.
USER 10001:10001
RUN python -c "from izlek.extract import ocr_ready; assert ocr_ready(), 'tur+eng unavailable'"
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=8s --start-period=10s --retries=3 \
    CMD ["python", "-c", "from http.client import HTTPConnection; c=HTTPConnection('127.0.0.1',8765,timeout=6); c.request('GET','/api/health'); r=c.getresponse(); raise SystemExit(r.status != 200 or r.read(32) != b'izlek-ready')"]
CMD ["python", "-m", "izlek", "--host", "0.0.0.0"]
