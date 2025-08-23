#!/usr/bin/env bash
set -e

# FastAPI（バックエンド）
uvicorn app.api:app --host 0.0.0.0 --port 8000 &

# Streamlit（フロント）
streamlit run app/ui.py --server.port 7860 --server.address 0.0.0.0
