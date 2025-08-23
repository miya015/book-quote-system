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
