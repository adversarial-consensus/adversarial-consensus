"""ingest.py : lit les fichiers d'AD (data/*.txt|*.md) et indexe dans Chroma.
Un fichier = un AD. fr_doc et ad_number depuis le nom de fichier.
doc_type NPRM ou RULE déduit du texte.
Dédoublonnage par hash. Indexe avec bge-large-en-v1.5.
Usage: python ingest.py [--only FR_DOC1,FR_DOC2,...]"""
import sys
import re
import argparse
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from chunker import chunk_id, chunk_text, doc_metadata, extract_target_fr_doc

DATA_DIR = Path("data")
DB_DIR = "chroma_db"
COLLECTION = "ads"
MODEL_NAME = "BAAI/bge-large-en-v1.5"


def parse_only_arg(only_str: str):
    """Parse --only argument: comma-separated FR Doc numbers."""
    return [s.strip() for s in only_str.split(",") if s.strip()]


def main(data_dir: Path = DATA_DIR, only_fr_docs: list = None):
    if only_fr_docs:
        print(f"Mode --only: reindexing {only_fr_docs}")
        files = sorted(p for p in data_dir.iterdir() if p.suffix.lower() == ".txt" and p.stem in only_fr_docs)
    else:
        files = sorted(p for p in data_dir.iterdir() if p.suffix.lower() == ".txt")
    print(f"{len(files)} fichiers trouvés dans {data_dir}")

    try:
        model = SentenceTransformer(MODEL_NAME)
    except Exception as e:
        print(f"ERREUR: Impossible de charger le modèle {MODEL_NAME}")
        print(f"Détails: {e}")
        print("Vérifiez la connexion réseau/DNS ou le cache HF.")
        sys.exit(1)

    client = chromadb.PersistentClient(path=DB_DIR)

    if only_fr_docs:
        # Delete existing chunks for these FR Docs only
        col = client.get_collection(COLLECTION)
        for fr_doc in only_fr_docs:
            try:
                col.delete(where={"fr_doc": fr_doc})
                print(f"  Supprimé chunks existants pour FR Doc {fr_doc}")
            except Exception as e:
                print(f"  Attention: impossible de supprimer {fr_doc}: {e}")
    else:
        # Full reindex: delete and recreate collection
        try:
            client.delete_collection(COLLECTION)
        except Exception:
            pass
        col = client.create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})

    if not only_fr_docs:
        col = client.get_collection(COLLECTION)

    seen, total = set(), 0
    nprm_count = 0
    for f in files:
        fr_doc = f.stem
        raw = f.read_text(encoding="utf-8", errors="ignore")

        # extract_target_fr_doc now uses EXTEND_TO_END by default
        text = extract_target_fr_doc(raw, fr_doc)

        meta = doc_metadata(fr_doc, text)
        ids, docs, metas = [], [], []
        for i, ch in enumerate(chunk_text(text)):
            cid = chunk_id(fr_doc, ch)
            if cid in seen:
                continue
            seen.add(cid)
            ids.append(cid)
            docs.append(ch)
            metas.append({**meta, "source_file": f.name, "chunk_idx": i})

        if ids:
            embs = model.encode(docs, normalize_embeddings=True).tolist()
            col.add(ids=ids, documents=docs, embeddings=embs, metadatas=metas)
            total += len(ids)
            if meta["doc_type"] == "NPRM":
                nprm_count += 1
            print(f"  {f.name}: FR {fr_doc} [{meta['doc_type']}] ad={meta['ad_number']} -> {len(ids)} chunks")

    if only_fr_docs:
        print(f"\nReindexé: {total} chunks pour {only_fr_docs}")
    else:
        print(f"\nTotal: {total} chunks indexes ({nprm_count} NPRM, {total - nprm_count} RULE)")
        expected_nprm = {"2026-20930", "2026-21012", "2026-22564", "2026-22664", "2026-21008"}
        found_nprm = set()
        for f in files:
            fr_doc = f.stem
            raw = f.read_text(encoding="utf-8", errors="ignore")
            text = extract_target_fr_doc(raw, fr_doc)
            meta = doc_metadata(fr_doc, text)
            if meta["doc_type"] == "NPRM":
                found_nprm.add(fr_doc)
        print(f"NPRM detectes: {sorted(found_nprm)}")
        missing = expected_nprm - found_nprm
        if missing:
            print(f"WARNING: NPRM MANQUANTS: {sorted(missing)}")
        else:
            print("OK: Tous les 5 NPRM attendus sont detectes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Index AD documents into ChromaDB")
    parser.add_argument("--only", type=str, help="Comma-separated FR Doc numbers to reindex (e.g., 2026-15455,2026-13063)")
    parser.add_argument("data_dir", nargs="?", default="data", help="Data directory (default: data)")
    args = parser.parse_args()

    only_fr_docs = parse_only_arg(args.only) if args.only else None
    main(Path(args.data_dir), only_fr_docs)