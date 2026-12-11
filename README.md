# Apartment Lease Summary Tool

CS 410 Text Information Systems, Fall 2026, UIUC

**Team:** Shailee Patel (shailee2, coordinator), Neel Rajesh (neelrr2), Megna Naidu (megnan2)

College students often sign apartment leases without fully understanding terms like rent, fees, security deposits, maintenance responsibilities and early termination. Leases are long and hard to search, so finding one rule can take a while.

This tool lets a student upload a lease PDF and either **pick a topic** (for example "Late fees" or "Pets") or **ask a question in their own words** (for example "Can I have a dog?"). It finds the relevant parts of the lease and shows a short summary built from the lease's own sentences. Each sentence is labeled with the page number and the section of the lease it came from, so the student can check the original wording.

There is a web app (Streamlit) and a command-line version. Both use the same backend.

video walkthrough: https://mediaspace.illinois.edu/media/t/1_ol5yskem
---

## 1. Setup

### Requirements

| Requirement | Version | Why |
|---|---|---|
| Python | 3.12 or newer (tested with 3.13) | Pyserini needs 3.12+ |
| Java (JDK) | **21** | Pyserini runs Lucene, which is written in Java |
| pip packages | see `requirements.txt` | `pymupdf`, `pyserini`, `streamlit` |

Tested with pymupdf 2.2, pyserini 2.5.0 and streamlit 1.68.0.

**Check Java first.** This is the most common setup problem.

```bash
java -version      # should print version "21..."
```

If Java 21 is missing:
- macOS: `brew install openjdk@21`, then follow the `brew` message about adding it to your PATH (or set `JAVA_HOME`).
- Windows or Linux: install "Eclipse Temurin 21" (JDK) from adoptium.net, or on Ubuntu run `sudo apt install openjdk-21-jdk`.

### Install

```bash
git clone <this repository URL>
cd LeaseSummaryTool
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Installing Pyserini also installs PyTorch, so the install is large and can take a few minutes.

---

## 2. How to use it

Run all commands from inside the `LeaseSummaryTool` folder.

### Web app (recommended)

```bash
streamlit run app.py
```

This opens the app in your browser (usually at http://localhost:8501).

1. Choose **Upload my lease** and select a PDF, or choose **Try a sample lease** to use one of the two leases in `data/sample_leases/`.
2. The app reads and indexes the lease. This takes a few seconds the first time.
3. **Summary by topic** tab: pick any of the 14 topics (lease dates, rent and payment, late fees, security deposit, other fees, utilities, maintenance and repairs, pets, early termination, subletting and roommates, move-out and notice, renewal, landlord entry, rules). Check "Include all topics" for a full summary of the lease.
4. **Ask a question** tab: type a question such as "How much notice do I need before moving out?" and click **Ask**.
5. Under every answer, click **Show the lease text these came from** to see the full passages that were retrieved.

### Command-line version

```bash
python main.py
```

Enter the path to a lease PDF (for example `data/sample_leases/sample2.pdf`). Then type:
- a question, such as `Can I sublet my apartment?`
- a topic number from the list that is printed
- `all` for a summary of every topic
- `topics` to see the topic list again
- `exit` to quit

### Evaluation

```bash
python evaluate.py           # per-question results and averages
python evaluate.py --quiet   # averages only
```

See Section 4 for what this measures.

---

## 3. How it works

```
lease.pdf
   │  processor.py
   ▼
Extract text per page (PyMuPDF)
   ▼
Remove repeated headers/footers, detect section headings
   ▼
Split each page into 150-word passages (30-word overlap) ──► data/corpus/passages.jsonl
   │  retrieval.py
   ▼
Build a Lucene index with Pyserini ──► data/index/
   ▼
Topic keywords or user question ──► query expansion ──► BM25 search (top 5 passages)
   │  summarizer.py
   ▼
Split passages into sentences, score them, keep the best 1-3
   ▼
Summary with page number and section name  (app.py / main.py)
```

### `processor.py`: reading and splitting the lease
- **Text extraction:** PyMuPDF pulls the text from each page.
- **Header and footer removal:** a line that appears on at least 60% of pages (with numbers ignored, so "Page 3 of 20" and "Page 4 of 20" count as the same line) is treated as a header or footer and removed. Without this, lines like the property name and page numbers ended up in summaries.
- **Section detection:** short lines written in capital letters, such as `5. UTILITIES AND OTHER CHARGES` or `ARTICLE 2` followed by its title, are treated as section headings. Every word is tagged with the section it belongs to. This is how each answer can say which section it came from.
- **Chunking:** each page is split into passages of 150 words, where each passage shares 30 words with the one before it. The overlap keeps a sentence that falls on a boundary from being lost. Each passage stores its page number, section names, and its text grouped by section.

### `retrieval.py`: indexing and search
- Passages are written as JSON lines and indexed with Pyserini's Lucene indexer.
- Search uses **BM25** (k1 = 1, b = 1), the ranking function from class. It scores a passage higher when it contains the query's words, especially words that are rare in the lease.
- **Query expansion:** students and leases use different words, for example "dog" vs. "animal" or "break my lease" vs. "early termination". A small hand-written list of synonyms and phrases adds the lease's wording to the query. Each added word is only added once, so it can't drown out the user's own words.

### `summarizer.py`: building the summary
The summary is **extractive**. It picks whole sentences from the lease rather than writing new text, so it can't change what the lease says.
- **Sentence splitting** handles abbreviations ("p.m.", "e.g."), dollar amounts ("$1,250.00") and clause numbers ("2.1 Payment date.") so sentences are not cut in the wrong place.
- **Filtering:** it skips sentence pieces cut off at a passage boundary, clause titles shorter than 5 words, and signature lines or blank form fields.
- **Scoring:** a sentence scores higher when it contains query words, weighted by how rare each word is in this lease (IDF). Words like "lease" or "tenant" appear everywhere, so they count very little. Words added by query expansion count half as much as the user's own words. The score is also multiplied by how well the sentence's passage ranked in BM25.
- **Question type:** for "how much" or fee questions, sentences with a dollar amount get a boost. For "when" questions, sentences with a date get a boost.
- It returns up to 3 sentences that score at least half as well as the best sentence.

### `topics.py`, `pipeline.py`, `app.py`, `main.py`
- `topics.py` maps each topic in the menu to keywords that leases commonly use for it.
- `pipeline.py` has the `LeaseIndex` class, which runs the steps above for one PDF and offers `ask(question)` and `topic(name)`. The web app, command-line tool and evaluation all use it.
- `app.py` is the Streamlit web interface. Each uploaded lease is indexed in its own temporary folder and cached, so switching tabs doesn't rebuild the index.
- `main.py` is the command-line interface.

---

## 4. Evaluation

We hand-labeled which passages of `data/sample_leases/sample2.pdf` (20 pages, 60 passages) answer each of 10 common student questions. `evaluate.py` runs each question, takes the top 5 passages, and compares them with the labels using:
- **Precision@5:** what fraction of the 5 results are correct.
- **Recall@5:** what fraction of the correct passages appear in the top 5.
- **NDCG@5:** like recall, but gives more credit when correct passages are ranked higher.

The topic menu is evaluated with the same labels. Each topic is matched to the question it covers, for example "Late fees" to "What happens if I pay rent late?".

| Version | Mean Precision@5 | Mean Recall@5 | Mean NDCG@5 |
|---|---|---|---|
| First version (free-text questions) | 0.340 | 0.798 | 0.682 |
| Final version, free-text questions | 0.360 | 0.848 | 0.770 |
| Final version, topic menu | 0.360 | 0.843 | 0.841 |

Most questions have only 1 to 3 correct passages, so the highest possible Precision@5 is low. Recall and NDCG are the more useful numbers here. Gains over the first version came from removing headers and footers, fixing duplicate query expansion terms, and adding wording such as "nonrenewal" for move-out questions. The weakest questions are "When does my lease begin?" and "How much is my monthly rent?". Their answers appear in several different sections of the lease, and only some of those passages make the top 5.

We also checked the summaries by hand on both sample leases. For example, "When does my lease end?" now returns "The fixed lease term begins August 1, 2026, and ends July 31, 2027" (sample1, page 1, section 2. Lease term). An earlier version returned a page header there instead.

---

## 5. Limitations

- **Scanned PDFs are not supported.** The tool needs a PDF with selectable text, and it shows an error for image-only PDFs. Adding OCR would fix this.
- **Keyword-based.** BM25 and the synonym list match words, not meaning. A question worded very differently from the lease may miss the answer. Embedding-based (dense) retrieval would be a natural next step.
- **Section detection assumes headings are in capital letters**, which is common in leases but not universal. If no headings are found, answers just show the page number.
- **Evaluation is small.** It uses 10 questions on one lease, and both sample leases are fictional test documents.
- **Not legal advice.** The tool points students to the relevant clauses. They should still read the full clause, and ask the landlord or campus tenant services if unsure.

---

## 6. Project files

```
LeaseSummaryTool/
├── app.py              Streamlit web app
├── main.py             command-line app
├── pipeline.py         LeaseIndex: runs all steps for one lease
├── processor.py        PDF text extraction, header removal, section detection, chunking
├── retrieval.py        Pyserini indexing, BM25 search, query expansion
├── summarizer.py       sentence splitting and scoring for the summary
├── topics.py           topic menu and its keywords
├── evaluate.py         Precision/Recall/NDCG evaluation on hand-labeled passages
├── requirements.txt
└── data/
    └── sample_leases/  two fictional sample leases (sample1.pdf: 4 pages, sample2.pdf: 20 pages)
```

`data/corpus/` and `data/index/` are created when a lease is loaded and are not stored in the repository.
