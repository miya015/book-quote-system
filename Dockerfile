FROM python:3.11-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 必要パッケージ（Tesseract日本語・OSD含む / OpenCV用の最小Xライブラリ）
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-jpn tesseract-ocr-osd libtesseract-dev \
    libglib2.0-0 libgl1 libsm6 libxrender1 libxext6 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/
RUN python -m pip install --upgrade pip && pip install -r requirements.txt

# アプリ本体
COPY app /app/app
COPY config /app/config
COPY scripts /app/scripts

# データ・モデル・キャッシュはボリュームで
VOLUME ["/app/data", "/app/models", "/root/.cache/huggingface"]

# 環境変数（.envで上書き可）
ENV SENTENCE_MODEL="intfloat/multilingual-e5-small" \
    NGRAM_N=2 \
    OBSIDIAN_VAULT="MyVault" \
    OBSIDIAN_FILE="Quotes.md" \
    HF_HOME="/root/.cache/huggingface" \
    PYTHONPATH="/app"

EXPOSE 7860 8000

# 起動スクリプト（FastAPI + Streamlit）
RUN chmod +x /app/scripts/start.sh
CMD ["/app/scripts/start.sh"]
