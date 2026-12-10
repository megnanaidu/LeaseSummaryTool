import math
import re

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "what", "when", "where", "which",
    "how", "are", "was", "were", "does", "can", "have", "has", "had", "will", "would",
    "should", "could", "about", "much", "who", "whom", "need", "any", "there", "their",
    "your", "you", "into", "before", "after", "may", "must", "shall", "not", "all", "our",
    "happens", "happen", "allowed", "able", "get",
}

# Abbreviations whose period should not end a sentence.
ABBREVIATIONS = ["a.m.", "p.m.", "e.g.", "i.e.", "etc.", "No.", "no.", "Inc.", "Co.", "Ltd.",
                 "St.", "Ave.", "Apt.", "Mr.", "Ms.", "Mrs.", "Dr.", "U.S.", "approx.", "vs."]
PLACEHOLDER = "<DOT>"

MIN_SENTENCE_WORDS = 5


def stem(word):
    """Very small stemmer so 'fees'/'fee' and 'terminated'/'terminate' match."""
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def tokenize(text):
    return [stem(w) for w in re.findall(r"[a-z][a-z'-]{2,}", text.lower()) if w not in STOPWORDS]


def split_sentences(text):
    protected = text
    for abbreviation in ABBREVIATIONS:
        protected = protected.replace(abbreviation, abbreviation.replace(".", PLACEHOLDER))
    # Keep decimals like $1,250.00 and clause numbers like 2.1 together.
    protected = re.sub(r"(?<=\d)\.(?=\d)", PLACEHOLDER, protected)
    # Split after . ! ? when the next sentence starts with a capital letter,
    # a quote or bracket, or a clause number such as '2.3 Returned payments.'
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(]|\d+(?:<DOT>\d+)+\s)", protected)
    return [part.replace(PLACEHOLDER, ".").strip() for part in parts if part.strip()]


def clean_sentence(sentence):
    """Remove a leading clause number and short clause title, like '2.2 Late rent.'"""
    sentence = re.sub(r"^\d+(\.\d+)*\s+", "", sentence)
    return sentence


MONEY_WORDS = {"much", "cost", "costs", "fee", "fees", "deposit", "rent", "price", "charge", "charges", "pay", "amount"}
DATE_WORDS = {"when", "date", "dates", "begin", "begins", "start", "starts", "end", "ends", "deadline", "until"}
MONTHS = r"(January|February|March|April|May|June|July|August|September|October|November|December)"


def answer_type_bonus(query, sentence):
    """Questions like 'how much...' are usually answered by a sentence with a dollar
    amount, and 'when...' questions by a sentence with a date."""
    query_words = set(re.findall(r"[a-z]+", query.lower()))
    bonus = 1.0
    if query_words & MONEY_WORDS and "$" in sentence:
        bonus *= 1.5
    if query_words & DATE_WORDS and re.search(MONTHS + r"\s+\d{1,2}", sentence):
        bonus *= 1.5
    return bonus


def looks_like_form_text(sentence):
    """Signature lines and blank form fields, like 'Date: ________'."""
    return "___" in sentence or sum(c.isalpha() for c in sentence) < 0.5 * len(sentence)


def build_idf(passages):
    """Inverse document frequency of each word across all passages of the lease.
    Words that appear everywhere (like 'lease' or 'tenant') get a low weight."""
    doc_freq = {}
    for passage in passages:
        for word in set(tokenize(passage["contents"])):
            doc_freq[word] = doc_freq.get(word, 0) + 1
    total = len(passages)
    return {word: math.log((total + 1) / (count + 0.5)) for word, count in doc_freq.items()}


def passage_sentences(result):
    """Yield (sentence, section) pairs for a search result."""
    segments = result.get("segments")
    if not segments:
        segments = [{"section": result.get("section", ""), "text": result["contents"]}]
    for segment in segments:
        for sentence in split_sentences(segment["text"]):
            yield sentence, segment["section"]


def summarize(query, results, top_k=3, extra_terms=None, idf=None, min_ratio=0.5):
    """Pick the sentences from the retrieved passages that best match the query.

    query       -- the user's question or topic keywords
    results     -- search results from retrieval.search
    extra_terms -- expansion words (synonyms); they count half as much as the user's own words
    idf         -- word weights from build_idf; without it every word counts the same
    """
    weights = {}
    for word in tokenize(query):
        weights[word] = 1.0
    for word in tokenize(" ".join(extra_terms or [])):
        weights.setdefault(word, 0.5)
    if not weights or not results:
        return []

    top_score = max(result["score"] for result in results) or 1.0
    candidates = []
    seen = []
    for result in results:
        for sentence, section in passage_sentences(result):
            if not sentence[0].isupper() and not sentence[0].isdigit():
                continue  # starts in the middle of a sentence (chunk boundary)
            if sentence[-1] not in ".!?:":
                continue  # cut off at the end of the chunk
            text = clean_sentence(sentence)
            if len(text.split()) < MIN_SENTENCE_WORDS:
                continue  # clause titles like '2.1 Payment date.'
            if looks_like_form_text(text):
                continue
            words = set(tokenize(text))
            matched = [w for w in weights if w in words]
            if not matched:
                continue
            match_score = sum(weights[w] * (idf.get(w, 1.0) if idf else 1.0) for w in matched)
            score = match_score * (0.5 + 0.5 * result["score"] / top_score) * answer_type_bonus(query, text)
            if any(text in s or s in text for s in seen):
                continue
            seen.append(text)
            candidates.append({"text": text, "page": result["page"], "section": section,
                               "score": score, "passage_id": result["id"]})

    if not candidates:
        return []
    candidates.sort(key=lambda c: c["score"], reverse=True)
    best = candidates[0]["score"]
    return [c for c in candidates if c["score"] >= min_ratio * best][:top_k]


if __name__ == "__main__":
    from retrieval import create_searcher, search, expansion_terms

    index_dir = "data/index"
    searcher = create_searcher(index_dir)

    query = "What happens if I pay rent late?"
    results = search(searcher, query)

    summary = summarize(query, results, extra_terms=expansion_terms(query))

    print("Query:", query)
    print("\nSummary:")

    for sentence in summary:
        print(f"- {sentence['text']} (Page {sentence['page']})")
