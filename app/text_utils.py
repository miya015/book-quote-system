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
