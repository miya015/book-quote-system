#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/data/raw" \
         "$ROOT/data/ocr" \
         "$ROOT/data/index" \
         "$ROOT/data/embeddings" \
         "$ROOT/hf_cache" \
         "$ROOT/models"

echo "Initialized directories under $ROOT"
echo "Put your book images under: data/raw/<book_id>/*.jpg"
