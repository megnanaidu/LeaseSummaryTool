"""Shared steps used by the command-line tool (main.py), the web app (app.py)
and the evaluation (evaluate.py): read a lease PDF, split it into passages,
index the passages with Pyserini, then search and summarize."""
import os
import shutil

from processor import extract_text, chunk_pages, preprocess_corpus
from retrieval import build_index, create_searcher, search, expansion_terms
from summarizer import build_idf, summarize
from topics import TOPICS


class LeaseIndex:
    def __init__(self, pdf_path, work_dir="data"):
        self.pdf_path = pdf_path
        corpus_dir = os.path.join(work_dir, "corpus")
        index_dir = os.path.join(work_dir, "index")

        self.pages = extract_text(pdf_path)
        self.passages = chunk_pages(self.pages)
        if not any(p["contents"].strip() for p in self.passages):
            raise ValueError("No text could be extracted. The PDF may be a scanned image.")

        preprocess_corpus(self.passages, corpus_dir)
        if os.path.exists(index_dir):
            shutil.rmtree(index_dir)
        build_index(corpus_dir, index_dir)
        self.searcher = create_searcher(index_dir)
        self.idf = build_idf(self.passages)

    def ask(self, question, top_k=5, summary_size=3):
        """Answer a free-text question. Returns (summary sentences, supporting passages)."""
        results = search(self.searcher, question, top_k=top_k)
        summary = summarize(question, results, top_k=summary_size,
                            extra_terms=expansion_terms(question), idf=self.idf)
        return summary, results

    def topic(self, topic, top_k=5, summary_size=3):
        """Summarize one of the predefined topics in topics.py."""
        keywords = TOPICS[topic]
        results = search(self.searcher, keywords, top_k=top_k)
        summary = summarize(keywords, results, top_k=summary_size, idf=self.idf)
        return summary, results
