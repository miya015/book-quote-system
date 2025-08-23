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
