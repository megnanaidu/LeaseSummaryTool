import json
import os
import re
from collections import Counter

import pymupdf


def extract_text(input_file):
    """Return a list with the raw text of each page of the PDF."""
    try:
        document = pymupdf.open(input_file)
    except Exception as error:
        raise ValueError(f"Could not open '{input_file}' as a PDF: {error}")
    pages = []
    for page in document:
        pages.append(page.get_text())
    document.close()
    return pages


def clean_text(text):
    return " ".join(text.split())


def normalize_line(line):
    """Collapse spaces and replace numbers so 'Page 3 of 20' and 'Page 4 of 20' match."""
    return re.sub(r"\d+", "#", clean_text(line)).lower()


PAGE_NUMBER = re.compile(r"^page\s+#(\s+of\s+#)?$")


def find_boilerplate(pages, min_fraction=0.6):
    """Find header and footer lines that repeat on most pages."""
    if len(pages) < 2:
        return set()
    counts = Counter()
    for page in pages:
        lines = {normalize_line(line) for line in page.splitlines() if line.strip()}
        counts.update(lines)
    cutoff = max(2, min_fraction * len(pages))
    return {line for line, count in counts.items() if count >= cutoff and len(line) <= 100}


def is_boilerplate(line, boilerplate):
    normalized = normalize_line(line)
    return normalized in boilerplate or bool(PAGE_NUMBER.match(normalized))


NUMBERED_HEADING = re.compile(r"^\d+\.\s+\S")
PREFIX_HEADING = re.compile(r"^(ARTICLE|SECTION|ADDENDUM|EXHIBIT|SCHEDULE)\s+[A-Z0-9]+$", re.IGNORECASE)


def is_heading(line):
    """A short line written in capital letters, like '5. UTILITIES' or 'ARTICLE 2'."""
    text = clean_text(line)
    letters = [c for c in text if c.isalpha()]
    if len(letters) < 3 or len(text) > 80:
        return False
    upper_ratio = sum(c.isupper() for c in letters) / len(letters)
    return upper_ratio > 0.85


def heading_title(text):
    """Turn '5. UTILITIES AND OTHER CHARGES' into '5. Utilities and other charges'."""
    if text.isupper() or sum(c.isupper() for c in text if c.isalpha()) > 0.85 * sum(c.isalpha() for c in text):
        text = text.capitalize()
        text = re.sub(r"^(\d+\.\s+)(\w)", lambda m: m.group(1) + m.group(2).upper(), text)
    return text


def label_words(pages):
    """Split every page into words, and tag each word as boilerplate or heading text
    and with the lease section it belongs to."""
    boilerplate = find_boilerplate(pages)
    labeled_pages = []
    current_section = ""
    for page in pages:
        lines = page.splitlines()
        words = []
        i = 0
        while i < len(lines):
            line = lines[i]
            line_words = line.split()
            if not line_words:
                i += 1
                continue
            # 'ARTICLE 2', 'ARTICLE 3', ... appear on every page but are section headings, not headers.
            if not PREFIX_HEADING.match(clean_text(line)) and is_boilerplate(line, boilerplate):
                words.extend((w, "boilerplate", current_section) for w in line_words)
                i += 1
                continue
            if is_heading(line):
                title = clean_text(line)
                # 'ARTICLE 2' is followed by its title on the next line.
                if PREFIX_HEADING.match(title) and i + 1 < len(lines) and lines[i + 1].strip():
                    next_line = lines[i + 1]
                    if not is_boilerplate(next_line, boilerplate) and len(clean_text(next_line)) <= 80:
                        current_section = f"{title.title()}: {clean_text(next_line)}"
                        words.extend((w, "heading", current_section) for w in line_words + next_line.split())
                        i += 2
                        continue
                current_section = heading_title(title)
                words.extend((w, "heading", current_section) for w in line_words)
                i += 1
                continue
            words.extend((w, "text", current_section) for w in line_words)
            i += 1
        labeled_pages.append(words)
    return labeled_pages


def make_segments(chunk):
    """Group a chunk's body words by section, leaving out headers and headings."""
    segments = []
    for word, kind, section in chunk:
        if kind != "text":
            continue
        if segments and segments[-1]["section"] == section:
            segments[-1]["words"].append(word)
        else:
            segments.append({"section": section, "words": [word]})
    return [{"section": s["section"], "text": " ".join(s["words"])} for s in segments]


def chunk_pages(pages, chunk_size=150, overlap=30):
    """Split each page into overlapping word windows.

    Chunk boundaries (and so passage ids) are the same as the original version,
    which keeps the hand-labeled passage ids in evaluate.py valid. Repeated
    headers and footers are removed from the text that gets indexed."""
    passages = []
    for page_number, words in enumerate(label_words(pages), start=1):
        for start in range(0, len(words), chunk_size - overlap):
            end = start + chunk_size
            chunk = words[start:end]
            contents = " ".join(word for word, kind, _ in chunk if kind != "boilerplate")
            segments = make_segments(chunk)
            sections = []
            for segment in segments:
                if segment["section"] and segment["section"] not in sections:
                    sections.append(segment["section"])
            passages.append({
                "id": str(len(passages)),
                "contents": contents,
                "page": page_number,
                "section": "; ".join(sections),
                "segments": json.dumps(segments),
            })
            if end >= len(words):
                break
    return passages


def preprocess_corpus(passages, output_dir="data/corpus"):
    os.makedirs(output_dir, exist_ok=True)
    with open(os.path.join(output_dir, "passages.jsonl"), "w") as file:
        for doc in passages:
            file.write(json.dumps(doc) + "\n")


if __name__ == "__main__":
    pages = extract_text("data/sample_leases/sample1.pdf")
    passages = chunk_pages(pages)
    preprocess_corpus(passages)

    print("Total pages:", len(pages))
    print("Total passages:", len(passages))
    print("Corpus saved to data/corpus/passages.jsonl")
