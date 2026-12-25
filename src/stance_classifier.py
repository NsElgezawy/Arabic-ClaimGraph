from pathlib import Path
from functools import lru_cache
import json, torch
import numpy as np
from transformers import AutoTokenizer, AutoModelForSequenceClassification

ROOT = Path(__file__).absolute().parents[1]

@lru_cache(maxsize=1)
def load_model():
    folder = ROOT / "models/M2"
    cfg = json.loads((folder / "config.json").read_text(encoding="utf8"))
    tok = AutoTokenizer.from_pretrained(folder / "marbert_ft")
    model = AutoModelForSequenceClassification.from_pretrained(folder / "marbert_ft")
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()
    return cfg, tok, model

def predict_stance(replies, batch_size=32):
    single = isinstance(replies, str)
    texts = [replies] if single else list(replies)
    if not texts or not all(isinstance(t, str) and t.strip() for t in texts):
        raise ValueError("Provide non-empty reply text.")
    cfg, tok, model = load_model()
    chunks = []
    with torch.inference_mode():
        for i in range(0, len(texts), batch_size):
            batch = tok(texts[i:i+batch_size], padding=True, truncation=True,
                        max_length=cfg["max_length"], return_tensors="pt").to(model.device)
            chunks.append(torch.softmax(model(**batch).logits.float(), -1).cpu().numpy())
    probs = np.vstack(chunks) * np.asarray(cfg.get("prior_multipliers", [1,1,1]), dtype=float)
    probs = probs / probs.sum(axis=1, keepdims=True)
    rows = [dict(stance=cfg["labels"][int(p.argmax())],
                 **{"p_" + k: float(v) for k, v in zip(cfg["labels"], p)}) for p in probs]
    return rows[0] if single else rows
