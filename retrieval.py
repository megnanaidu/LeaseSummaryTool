import json
import re
import subprocess
import sys

from pyserini.search.lucene import LuceneSearcher


def build_index(input_dir, index_dir):
    cmd = [
        sys.executable,
        "-m", "pyserini.index.lucene",
        "--collection", "JsonCollection",
        "--input", input_dir,
        "--index", index_dir,
        "--generator", "DefaultLuceneDocumentGenerator",
        "--threads", "1",
        "--storePositions", "--storeDocvectors", "--storeRaw"
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def create_searcher(index_dir):
    searcher = LuceneSearcher(index_dir)
    searcher.set_bm25(k1=1, b=1)
    return searcher


# Words students tend to use, mapped to the words leases tend to use.
SYNONYMS = {
    "start": "begin begins commencement",
    "end": "ends expiration",
    "cancel": "terminate termination",
    "pets": "animals pet",
    "pet": "animals pets",
    "dog": "pet pets animal animals",
    "dogs": "pet pets animal animals",
    "cat": "pet pets animal animals",
    "cats": "pet pets animal animals",
    "cost": "fee charge payment",
    "fix": "repair maintenance",
    "broken": "repair maintenance",
    "leave": "vacate move-out",
    "sublease": "sublet subletting",
    "roommate": "occupant sublet assignment",
    "deposit": "security",
    "late": "fee charge",
    "utilities": "electricity gas water internet",
    "renew": "renewal",
    "smoke": "smoking vaping",
    "noise": "quiet hours",
    "guest": "guests occupancy",
    "enter": "entry access",
    "emergency": "urgent immediate",
    "repair": "repairs maintenance",
    "call": "contact notify",
}

PHRASES = {
    "move in": "possession lease term begins move-in",
    "move out": "vacate leave nonrenewal move-out",
    "break lease": "early termination",
    "break my lease": "early termination",
    "lease start": "lease term begins commencement",
    "lease end": "lease term ends expiration",
    "lease begin": "lease term begins commencement",
    "moving in": "possession lease term begins move-in",
    "moving out": "vacate leave nonrenewal move-out",
}


def expansion_terms(query):
    """Return the extra words added to a query, without repeats."""
    lowered = query.lower()
    original = set(re.findall(r"[a-z0-9'-]+", lowered))
    extra = []
    for phrase, words in PHRASES.items():
        if phrase in lowered:
            extra.extend(words.split())
    for word in re.findall(r"[a-z0-9'-]+", lowered):
        if word in SYNONYMS:
            extra.extend(SYNONYMS[word].split())
    unique = []
    for word in extra:
        if word not in original and word not in unique:
            unique.append(word)
    return unique


def expand_query(query):
    extra = expansion_terms(query)
    return query + (" " + " ".join(extra) if extra else "")


def search(searcher, query, top_k=5):
    expanded_query = expand_query(query)
    hits = searcher.search(expanded_query, top_k)
    results = []
    for hit in hits:
        doc = json.loads(searcher.doc(hit.docid).raw())
        results.append({
            "id": hit.docid,
            "score": hit.score,
            "contents": doc["contents"],
            "page": doc["page"],
            "section": doc.get("section", ""),
            "segments": json.loads(doc["segments"]) if "segments" in doc else None,
        })
    return results


if __name__ == "__main__":
    index_dir = "data/index"
    searcher = create_searcher(index_dir)
    query = "What happens if I pay rent late?"
    results = search(searcher, query)
    for result in results:
        print("\nPassage ID:", result["id"])
        print("Score:", result["score"])
        print("Page:", result["page"])
        print("Contents:", result["contents"])
