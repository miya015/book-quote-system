承知！この設計で、すぐ動かせる**Docker雛形＋docker-compose＋初期化スクリプト＆最小実装**を一式まとめて出します。
（※完全無料＆ローカル実行前提。埋め込みモデルは初回のみHugging Faceから自動DL。完全オフラインにしたい場合は`./models`へ事前配置してください。）

---

# ① ディレクトリ構成

```
book-quote-system/
├── app/
│   ├── api.py
│   ├── ui.py
│   ├── ingest.py
│   ├── indexer.py
│   ├── search.py
│   ├── obsidian_uri.py
│   ├── text_utils.py
│   └── config.py
├── scripts/
│   ├── init_dirs.sh
│   └── start.sh
├── config/
│   └── config.yaml
├── data/                # 生成・マウント先（初期化スクリプトで作成）
├── models/              # 事前DLするならここへ
├── hf_cache/            # 埋め込みモデルのキャッシュ
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

---

# ② Docker & Compose

## `Dockerfile`

```dockerfile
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
```

## `docker-compose.yml`

```yaml
version: "3.9"
services:
  quote:
    build: .
    image: book-quote-system:latest
    container_name: book-quote-system
    ports:
      - "7860:7860"   # Streamlit UI
      - "8000:8000"   # FastAPI
    environment:
      - SENTENCE_MODEL=${SENTENCE_MODEL}
      - NGRAM_N=${NGRAM_N}
      - OBSIDIAN_VAULT=${OBSIDIAN_VAULT}
      - OBSIDIAN_FILE=${OBSIDIAN_FILE}
      - HF_HOME=/root/.cache/huggingface
    volumes:
      - ./data:/app/data
      - ./models:/app/models
      - ./hf_cache:/root/.cache/huggingface
      - ./config:/app/config
    restart: unless-stopped
```

## `.env.example`

```env
SENTENCE_MODEL=intfloat/multilingual-e5-small
NGRAM_N=2
OBSIDIAN_VAULT=MyVault
OBSIDIAN_FILE=Quotes.md
```

---

# ③ 初期化＆起動スクリプト

## `scripts/init_dirs.sh`

```bash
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
```

## `scripts/start.sh`

```bash
#!/usr/bin/env bash
set -e

# FastAPI（バックエンド）
uvicorn app.api:app --host 0.0.0.0 --port 8000 &

# Streamlit（フロント）
streamlit run app/ui.py --server.port 7860 --server.address 0.0.0.0
```

---

# ④ 設定ファイル

## `config/config.yaml`

```yaml
embedding:
  model_env: SENTENCE_MODEL
  local_path: "./models"     # ここに同名ディレクトリ/モデルがあれば優先ロード
index:
  ngram_n_env: NGRAM_N
  hnsw:
    space: cosine
    ef_construction: 200
    M: 16
    ef_search: 64
obsidian:
  vault_env: OBSIDIAN_VAULT
  file_env: OBSIDIAN_FILE
paths:
  data_root: "./data"
  raw: "./data/raw"
  ocr: "./data/ocr"
  index: "./data/index"
  embeddings: "./data/embeddings"
```

---

# ⑤ Python要件

## `requirements.txt`

```
fastapi==0.112.2
uvicorn[standard]==0.30.6
streamlit==1.38.0
pydantic==2.9.0
pyyaml==6.0.2
tqdm==4.66.5
pillow==10.4.0
pytesseract==0.3.13
opencv-python-headless==4.10.0.84
numpy==1.26.4
pandas==2.2.2
hnswlib==0.8.0
sentence-transformers==3.0.1
```

---

# ⑥ アプリ実装（最小版）

## `app/config.py`

```python
from pathlib import Path
import os, yaml

def load_config():
    with open(Path(__file__).parent.parent / "config" / "config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    # env 反映
    cfg["embedding"]["model_name"] = os.getenv(cfg["embedding"]["model_env"], "intfloat/multilingual-e5-small")
    cfg["index"]["ngram_n"] = int(os.getenv(cfg["index"]["ngram_n_env"], "2"))
    cfg["obsidian"]["vault"] = os.getenv(cfg["obsidian"]["vault_env"], "MyVault")
    cfg["obsidian"]["file"]  = os.getenv(cfg["obsidian"]["file_env"], "Quotes.md")
    # 便利パス
    for k,v in cfg["paths"].items():
        cfg["paths"][k] = str(Path(v).resolve())
    return cfg

CFG = load_config()
```

## `app/text_utils.py`

```python
import re

def sentence_split(text: str):
    # 簡易分割（句点・改行で）
    parts = re.split(r'(?<=[。．！!？\?])\s*|\n+', text)
    return [p.strip() for p in parts if p.strip()]

def ngrams(s: str, n: int = 2):
    s = re.sub(r"\s+", "", s)
    if len(s) <= n:
        return [s] if s else []
    return [s[i:i+n] for i in range(len(s)-n+1)]

def to_ngram_query(q: str, n: int = 2):
    toks = ngrams(q, n)
    return " ".join(toks) if toks else q
```

## `app/ingest.py`

```python
from pathlib import Path
import json, uuid
import cv2, pytesseract
from pytesseract import Output
from tqdm import tqdm
from .config import CFG

def preprocess(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.fastNlMeansDenoising(gray, None, 15, 7, 21)
    _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_OTSU | cv2.THRESH_BINARY)
    return th

def ocr_page(img_path: Path):
    img = cv2.imread(str(img_path))
    imgp = preprocess(img)
    data = pytesseract.image_to_data(imgp, lang="jpn", output_type=Output.DICT)
    words = [w for w, conf in zip(data["text"], data["conf"]) if w.strip() and conf != "-1"]
    confs = [int(c) for c in data["conf"] if c != "-1"]
    mean_conf = sum(confs)/max(len(confs),1)
    full_text = "".join(words)
    spans=[]
    for i, w in enumerate(data["text"]):
        if not w.strip(): continue
        x,y,wid,hei = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
        conf = int(data["conf"][i]) if data["conf"][i] != "-1" else 0
        spans.append({"bbox":[x,y,wid,hei],"conf":conf,"text":data["text"][i]})
    return full_text, mean_conf, spans

def ingest_book(book_id: str, raw_dir: Path=None, out_dir: Path=None, conf_threshold: int=70):
    raw_dir = raw_dir or Path(CFG["paths"]["raw"]) / book_id
    out_dir = out_dir or Path(CFG["paths"]["ocr"]) / book_id
    out_dir.mkdir(parents=True, exist_ok=True)

    images = sorted([p for p in raw_dir.glob("*") if p.suffix.lower() in [".jpg",".jpeg",".png"]])
    assert images, f"No images under {raw_dir}"

    for idx, imgp in enumerate(tqdm(images, desc=f"OCR {book_id}")):
        text, mean_conf, spans = ocr_page(imgp)
        rec = {
            "id": str(uuid.uuid4()),
            "book_id": book_id,
            "page": idx+1,
            "image_path": str(imgp),
            "mean_conf": mean_conf,
            "text": text,
            "spans": spans,
            "re_ocr_needed": bool(mean_conf < conf_threshold)  # 低信頼→再OCR候補
        }
        with open(out_dir / f"{idx+1:05d}.json", "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False)
    return str(out_dir)
```

## `app/indexer.py`

```python
from pathlib import Path
import json, sqlite3, numpy as np
from tqdm import tqdm
import hnswlib
from sentence_transformers import SentenceTransformer
from .text_utils import sentence_split, ngrams
from .config import CFG

DB_PATH = Path(CFG["paths"]["index"]) / "search.db"
IDX_BIN  = Path(CFG["paths"]["index"]) / "vector_global.bin"
IDX_META = Path(CFG["paths"]["index"]) / "vector_global_meta.json"

def ensure_db():
    Path(CFG["paths"]["index"]).mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    # メタ＋本文
    cur.execute("""
    CREATE TABLE IF NOT EXISTS docs (
      id TEXT PRIMARY KEY,
      book_id TEXT,
      page INTEGER,
      text TEXT
    );
    """)
    # n-gram用FTS5（docsのrowidをmirror）
    cur.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts
                   USING fts5(ngrams, content='docs', content_rowid='rowid');""")
    con.commit()
    return con

def load_model():
    # ローカル models/<model_name> があれば優先
    model_name = CFG["embedding"]["model_name"]
    local_dir = Path(CFG["embedding"]["local_path"]) / model_name
    if local_dir.exists():
        return SentenceTransformer(str(local_dir))
    return SentenceTransformer(model_name)

def add_book(con, book_id: str):
    ocr_dir = Path(CFG["paths"]["ocr"]) / book_id
    files = sorted(ocr_dir.glob("*.json"))
    assert files, f"No OCR json under {ocr_dir}"

    cur = con.cursor()
    # 文章チャンク：300–600字程度
    def chunks_of(text, min_len=300, max_len=600):
        sents = sentence_split(text)
        buf=[]
        for s in sents:
            if len("".join(buf)) + len(s) < max_len:
                buf.append(s)
                continue
            if len("".join(buf)) < min_len and sents:
                buf.append(s)
            yield "".join(buf)
            buf=[s]
        if buf:
            yield "".join(buf)

    rows=[]
    for f in tqdm(files, desc=f"Index text {book_id}"):
        rec = json.loads(Path(f).read_text(encoding="utf-8"))
        for ch in chunks_of(rec["text"]):
            rows.append((rec["id"]+"_"+str(len(rows)), book_id, rec["page"], ch))

    cur.executemany("INSERT OR REPLACE INTO docs(id, book_id, page, text) VALUES (?,?,?,?)", rows)

    # FTS5: n-gram化して挿入（rowid同期）
    n = CFG["index"]["ngram_n"]
    cur.execute("DELETE FROM docs_fts;")  # 再構築簡易対応
    cur.execute("SELECT rowid, text FROM docs;")
    pairs = cur.fetchall()
    fts_rows = [(rowid, " ".join(ngrams(txt, n))) for rowid, txt in pairs]
    cur.executemany("INSERT INTO docs_fts(rowid, ngrams) VALUES (?,?)", fts_rows)
    con.commit()

def build_vectors(con):
    cur = con.cursor()
    cur.execute("SELECT id, text FROM docs;")
    recs = cur.fetchall()
    ids = [r[0] for r in recs]
    texts = [r[1] for r in recs]

    model = load_model()
    embs = model.encode(texts, normalize_embeddings=True, show_progress_bar=True)
    embs = np.array(embs, dtype=np.float32)

    dim = embs.shape[1]
    idx = hnswlib.Index(space=CFG["index"]["hnsw"]["space"], dim=dim)
    idx.init_index(max_elements=len(ids), ef_construction=CFG["index"]["hnsw"]["ef_construction"], M=CFG["index"]["hnsw"]["M"])
    idx.add_items(embs, np.arange(len(ids)))
    idx.set_ef(CFG["index"]["hnsw"]["ef_search"])
    idx.save_index(str(IDX_BIN))

    # idマップ保存
    import json
    Path(IDX_META).write_text(json.dumps({"ids": ids}, ensure_ascii=False), encoding="utf-8")

def reindex_book(book_id: str):
    con = ensure_db()
    add_book(con, book_id)
    build_vectors(con)
    con.close()
```

## `app/search.py`

```python
import json, sqlite3, numpy as np, hnswlib
from pathlib import Path
from sentence_transformers import SentenceTransformer
from .text_utils import to_ngram_query
from .config import CFG

DB_PATH = Path(CFG["paths"]["index"]) / "search.db"
IDX_BIN  = Path(CFG["paths"]["index"]) / "vector_global.bin"
IDX_META = Path(CFG["paths"]["index"]) / "vector_global_meta.json"

def load_model():
    model_name = CFG["embedding"]["model_name"]
    local_dir = Path(CFG["embedding"]["local_path"]) / model_name
    if local_dir.exists():
        return SentenceTransformer(str(local_dir))
    return SentenceTransformer(model_name)

def search_fts(query: str, book_id: str|None=None, k: int=50):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    q = to_ngram_query(query, CFG["index"]["ngram_n"])
    where_book = "JOIN docs d ON d.rowid=docs_fts.rowid WHERE docs_fts MATCH ?"
    if book_id:
        sql = f"SELECT d.id, d.book_id, d.page, d.text FROM docs_fts {where_book} AND d.book_id=? LIMIT ?"
        rows = cur.execute(sql, (q, book_id, k)).fetchall()
    else:
        sql = f"SELECT d.id, d.book_id, d.page, d.text FROM docs_fts {where_book} LIMIT ?"
        rows = cur.execute(sql, (q, k)).fetchall()
    con.close()
    return rows

def search_vec(query: str, book_id: str|None=None, k: int=50):
    model = load_model()
    qv = model.encode([query], normalize_embeddings=True)
    idx = hnswlib.Index(space=CFG["index"]["hnsw"]["space"], dim=qv.shape[1])
    idx.load_index(str(IDX_BIN))
    idx.set_ef(CFG["index"]["hnsw"]["ef_search"])
    labels, dists = idx.knn_query(qv, k=k)
    labels = labels[0].tolist()
    # idマップ→メタ
    meta = json.loads(Path(IDX_META).read_text(encoding="utf-8"))
    idmap = meta["ids"]
    # 結果をdocsから引く
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    ret=[]
    for li in labels:
        id_ = idmap[li]
        row = cur.execute("SELECT id, book_id, page, text FROM docs WHERE id=?", (id_,)).fetchone()
        if not row: continue
        if book_id and row[1]!=book_id: continue
        ret.append(row)
    con.close()
    return ret[:k]

def rrf_merge(fts_rows, vec_rows, k=20, c=60):
    # rows: (id, book_id, page, text)
    def rank_map(rows):
        return {r[0]:i+1 for i,r in enumerate(rows)}
    f_rank = rank_map(fts_rows)
    v_rank = rank_map(vec_rows)
    ids = list({*f_rank.keys(), *v_rank.keys()})
    scored=[]
    for _id in ids:
        s = 0.0
        if _id in f_rank: s += 1.0/(c + f_rank[_id])
        if _id in v_rank: s += 1.0/(c + v_rank[_id])
        scored.append((_id, s))
    scored.sort(key=lambda x: x[1], reverse=True)
    # id→row辞書
    all_map = {r[0]:r for r in fts_rows+vec_rows}
    return [all_map[i] for i,_ in scored][:k]

def unified_search(query, book_id=None, topk=20):
    fts = search_fts(query, book_id, k=topk)
    vec = search_vec(query, book_id, k=topk)
    return rrf_merge(fts, vec, k=topk)
```

## `app/obsidian_uri.py`

```python
import urllib.parse as up
from .config import CFG

def build_advanced_uri(text: str, source_meta: dict):
    # Advanced URIプラグイン想定：append
    vault = CFG["obsidian"]["vault"]
    file_  = CFG["obsidian"]["file"]
    # 追記するテキスト（引用＋出典）
    payload = text.strip()
    meta = f"\n\n> source: {source_meta.get('book_id','')} p.{source_meta.get('page','')}\n"
    data = up.quote(payload + meta)
    vault_q = up.quote(vault)
    file_q  = up.quote(file_)
    return f"obsidian://advanced-uri?vault={vault_q}&filepath={file_q}&mode=append&data={data}"
```

## `app/api.py`（FastAPI最小）

```python
from fastapi import FastAPI, Query
from typing import Optional
from .search import unified_search
from .indexer import reindex_book
from .ingest import ingest_book

app = FastAPI(title="Book Quote System")

@app.get("/search")
def search(q: str = Query(..., min_length=1), book_id: Optional[str]=None, k: int=20):
    rows = unified_search(q, book_id, topk=k)
    return [{"id":r[0], "book_id":r[1], "page":r[2], "text":r[3][:500]} for r in rows]

@app.post("/ingest")
def ingest(book_id: str):
    path = ingest_book(book_id)
    return {"ok": True, "ocr_dir": path}

@app.post("/index")
def index(book_id: str):
    reindex_book(book_id)
    return {"ok": True}
```

## `app/ui.py`（Streamlit最小）

```python
import streamlit as st
from pathlib import Path
from app.search import unified_search
from app.ingest import ingest_book
from app.indexer import reindex_book
from app.obsidian_uri import build_advanced_uri
from app.config import CFG

st.set_page_config(page_title="書籍引用検索", layout="wide")
st.title("📚 書籍引用効率化システム（最小版）")

tab1, tab2 = st.tabs(["検索", "取り込み・索引"])

with tab1:
    c1, c2 = st.columns([3,1])
    with c1:
        q = st.text_input("キーワード / 文章（意味検索＋全文）", "")
    with c2:
        book_id = st.text_input("対象書籍（空=全体）", "")

    if st.button("検索する", use_container_width=True):
        if not q.strip():
            st.warning("検索語を入力してください。"); st.stop()
        res = unified_search(q, book_id or None, topk=20)
        if not res:
            st.info("結果なし"); st.stop()
        for r in res:
            rid, bkid, page, text = r
            st.markdown(f"**{bkid}** p.{page}  \n{text}")
            uri = build_advanced_uri(text, {"book_id": bkid, "page": page})
            st.markdown(f"[➕ Obsidianに追記]({uri})")
            st.divider()

with tab2:
    st.subheader("画像→OCR→索引の実行")
    bkid = st.text_input("book_id（例：mybook1）", "")
    if st.button("① OCR実行（data/raw/<book_id>/*.jpg）"):
        if not bkid: st.warning("book_idを入力"); st.stop()
        out = ingest_book(bkid)
        st.success(f"OCR出力: {out}")

    if st.button("② 索引再構築（FTS5+n-gram / ベクトル）"):
        if not bkid: st.warning("book_idを入力"); st.stop()
        reindex_book(bkid)
        st.success("索引を再構築しました。")

st.sidebar.info(f"データルート: {CFG['paths']['data_root']}")
```

---

# ⑦ 使い方（超速手順）

```bash
# 初回だけ
bash scripts/init_dirs.sh

# .envを必要に応じて編集
cp .env.example .env   # 値を好みで

# ビルド＆起動
docker compose up --build
```

1. 画像を`data/raw/<book_id>/`へ投入（例：`data/raw/mybook1/001.jpg ...`）
2. ブラウザで`http://localhost:7860`を開く
3. タブ「取り込み・索引」で

   * ① OCR実行 → ② 索引再構築
4. タブ「検索」でクエリ入力 → 結果の「➕ Obsidianに追記」をクリック

   * Obsidianに**Advanced URI**が入っていれば、指定Vault/ファイルへ追記されます
   * Vault名/ファイル名は`.env`で変更可

---

# ⑧ 補足・拡張ポイント（任意）

* **完全オフライン**：`models/intfloat/multilingual-e5-small/`を手動配置し、`.env`の`SENTENCE_MODEL`をそのパスに合わせると、ネット不要で起動可能。
* **再OCR（高精度）**：無料を守るため、PaddleOCRなどを第2段に増設可能（将来`ingest.py`にキュー追加）。
* **日本語全文精度**：現状は**n-gram FTS5**。MeCab等の形態素で改善するならホストに辞書を入れる構成に拡張。
* **バックエンドAPI**：`/search`, `/ingest`, `/index`を用意済み（外部クライアントや自動化に活用可）。

---

必要なら、このまま**サンプル画像一式に対するテスト実行ログ**や、**PaddleOCRを足した第2段OCR**も“その場で”書き足します。
