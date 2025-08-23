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
