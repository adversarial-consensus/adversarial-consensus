"""retrieve.py : retrieve(question, ad_number) -> liste de passages, filtre sur l'AD avant la recherche dense."""
import re

import chromadb
from sentence_transformers import SentenceTransformer

DB_DIR = "chroma_db"
COLLECTION = "ads"
MODEL_NAME = "BAAI/bge-large-en-v1.5"
# bge recommande ce préfixe pour les requêtes
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

_model = None
_col = None


def _init():
    global _model, _col
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
        _col = chromadb.PersistentClient(path=DB_DIR).get_collection(COLLECTION)


def _where(ad_number: str):
    """Accepte '2026-14-10', '2026–14–10' ou 'FR Doc 2026-20930'."""
    a = ad_number.strip().translate(str.maketrans({"–": "-", "—": "-"}))
    m = re.match(r"FR Doc\s+(\S+)", a, re.I)
    if m:
        return {"fr_doc": m.group(1)}
    return {"ad_number": a}


def retrieve(question: str, ad_number: str, k: int = 10, max_chars: int = 6000):
    """
    Retrieve passages for a given question and AD number.

    Args:
        question: The search query.
        ad_number: The AD number (e.g., "2026-14-10") or FR Doc number (e.g., "FR Doc 2026-20930").
        k: Maximum number of passages to return (default 10).
        max_chars: Maximum total characters across all returned passages (default 6000).
                   Passages are kept in similarity ranking order; no mid-passage cuts.

    Returns:
        List of passage dicts with keys: text, score, ad_number, doc_type, fr_doc, models.
        At most k passages, total length <= max_chars.
    """
    _init()
    emb = _model.encode([QUERY_PREFIX + question], normalize_embeddings=True).tolist()
    res = _col.query(query_embeddings=emb, n_results=k, where=_where(ad_number))

    passages = [
        {"text": d, "score": 1 - dist, **m}
        for d, dist, m in zip(res["documents"][0], res["distances"][0], res["metadatas"][0])
    ]

    # Apply max_chars budget: keep best passages in ranking order, no mid-passage cuts
    kept, total = [], 0
    for p in passages:
        if total + len(p["text"]) > max_chars:
            break
        kept.append(p)
        total += len(p["text"])
    return kept


if __name__ == "__main__":
    import sys
    for r in retrieve(sys.argv[2], sys.argv[1]):
        print(f"[{r['score']:.3f}] {r['ad_number']} ({r['doc_type']})\n{r['text'][:300]}\n")