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
