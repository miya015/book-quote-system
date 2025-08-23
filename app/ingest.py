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
