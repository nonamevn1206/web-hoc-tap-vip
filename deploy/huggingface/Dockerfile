FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    HOME=/home/user \
    PATH="/home/user/.local/bin:${PATH}" \
    MONETIZATION_ENABLED=false \
    ZOPALISH_GDRIVE_AUTHORIZED=false \
    ZOPALISH_STORAGE_PROVIDER=local \
    HOST_PLATFORM=huggingface

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg tesseract-ocr tesseract-ocr-eng tesseract-ocr-vie ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 user

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY ZopaCrawl/ ./ZopaCrawl/
COPY ZopaSpeech/ ./ZopaSpeech/
COPY docs/ ./docs/
COPY web_portal/ ./web_portal/
COPY data/omni_english.db ./data/omni_english.db
COPY data/aptis_practice.sqlite ./data/aptis_practice.sqlite
COPY data/ultra_exam_bank.sqlite ./data/ultra_exam_bank.sqlite
COPY data/vocab_vi_overlay.sqlite.gz ./data/vocab_vi_overlay.sqlite.gz
RUN gunzip -f ./data/vocab_vi_overlay.sqlite.gz
COPY data/ultra_curriculum.sqlite ./data/ultra_curriculum.sqlite
COPY data/resource_registry.sqlite ./data/resource_registry.sqlite
COPY data/knowledge_engine.sqlite ./data/knowledge_engine.sqlite

RUN mkdir -p /app/.cache /app/data/audio_cache && chown -R user:user /app

USER user

EXPOSE 7860

CMD ["sh", "-c", "uvicorn backend.server:app --host 0.0.0.0 --port ${PORT:-7860} --proxy-headers --forwarded-allow-ips='*'"]
