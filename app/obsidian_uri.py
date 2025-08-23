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
