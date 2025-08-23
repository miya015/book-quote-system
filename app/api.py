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
