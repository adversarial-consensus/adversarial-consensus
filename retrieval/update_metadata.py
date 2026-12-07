"""update_metadata.py : met à jour les métadonnées des chunks existants dans chroma_db."""
import sys
from pathlib import Path

import chromadb

from chunker import doc_metadata, extract_target_fr_doc

DATA_DIR = Path("data")
DB_DIR = "chroma_db"
COLLECTION = "ads"


def main():
    client = chromadb.PersistentClient(path=DB_DIR)
    col = client.get_collection(COLLECTION)

    # Get all existing data
    results = col.get(include=["metadatas", "documents"])
    total_chunks = len(results["ids"])
    print(f"Total chunks in DB: {total_chunks}")

    # Group by fr_doc
    fr_doc_to_indices = {}
    for idx, meta in enumerate(results["metadatas"]):
        fr_doc = meta.get("fr_doc")
        if fr_doc not in fr_doc_to_indices:
            fr_doc_to_indices[fr_doc] = []
        fr_doc_to_indices[fr_doc].append(idx)

    print(f"Unique FR Docs: {len(fr_doc_to_indices)}")

    # For each FR Doc, compute correct metadata and update
    nprm_count = 0
    rule_count = 0

    for fr_doc, indices in sorted(fr_doc_to_indices.items()):
        # Read the source file to compute correct metadata
        f = DATA_DIR / f"{fr_doc}.txt"
        if not f.exists():
            print(f"  WARNING: Source file not found for {fr_doc}")
            continue

        raw = f.read_text(encoding="utf-8", errors="ignore")
        text = extract_target_fr_doc(raw, fr_doc)
        meta = doc_metadata(fr_doc, text)

        # Count
        if meta["doc_type"] == "NPRM":
            nprm_count += 1
        else:
            rule_count += 1

        # Update all chunks for this FR Doc
        ids_to_update = [results["ids"][i] for i in indices]
        metadatas_to_update = []
        for i in indices:
            old_meta = results["metadatas"][i]
            new_meta = {
                **old_meta,
                "doc_type": meta["doc_type"],
                "ad_number": meta["ad_number"],
                "models": meta["models"],
            }
            metadatas_to_update.append(new_meta)

        col.update(ids=ids_to_update, metadatas=metadatas_to_update)
        print(f"  FR {fr_doc}: [{meta['doc_type']}] ad={meta['ad_number']} -> {len(ids_to_update)} chunks updated")

    print(f"\nSummary: {nprm_count} NPRM, {rule_count} RULE ({len(fr_doc_to_indices)} total FR Docs)")

    # Final verification
    print("\n=== Final Verification ===")
    results = col.get(include=["metadatas"])
    seen = {}
    for meta in results["metadatas"]:
        fr = meta.get("fr_doc")
        if fr not in seen:
            seen[fr] = {"doc_type": meta.get("doc_type"), "ad_number": meta.get("ad_number"), "count": 0}
        seen[fr]["count"] += 1

    for fr in sorted(seen.keys()):
        s = seen[fr]
        print(f"FR Doc: {fr}, doc_type: {s['doc_type']}, ad_number: {s['ad_number']}, chunks: {s['count']}")

    # Count by doc_type
    nprm_total = sum(1 for s in seen.values() if s["doc_type"] == "NPRM")
    rule_total = sum(1 for s in seen.values() if s["doc_type"] == "RULE")
    print(f"\nTotal unique FR Docs: {len(seen)}")
    print(f"NPRM: {nprm_total}, RULE: {rule_total}")

    expected_nprm = {"2026-20930", "2026-21012", "2026-22564", "2026-22664", "2026-21008"}
    found_nprm = {fr for fr, s in seen.items() if s["doc_type"] == "NPRM"}
    print(f"Expected NPRM: {sorted(expected_nprm)}")
    print(f"Found NPRM: {sorted(found_nprm)}")
    missing = expected_nprm - found_nprm
    if missing:
        print(f"WARNING: NPRM MANQUANTS: {sorted(missing)}")
    else:
        print("OK: Tous les 5 NPRM attendus sont detectes")


if __name__ == "__main__":
    main()