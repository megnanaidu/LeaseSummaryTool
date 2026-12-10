import math
import sys

from pipeline import LeaseIndex
from retrieval import search
from topics import TOPICS


def compute_precision(results, relevant_docs, k=5):
    count = 0
    for result in results[:k]:
        if result["id"] in relevant_docs:
            count += 1
    return count / k


def compute_recall(results, relevant_docs, k=5):
    if not relevant_docs:
        return 0
    count = 0
    for result in results[:k]:
        if result["id"] in relevant_docs:
            count += 1
    return count / len(relevant_docs)


def compute_ndcg(results, relevant_docs, k=5):
    dcg = 0
    idcg = 0
    for i, result in enumerate(results[:k]):
        if result["id"] in relevant_docs:
            dcg += 1 / math.log2(i + 2)
    for i in range(min(k, len(relevant_docs))):
        idcg += 1 / math.log2(i + 2)
    if idcg == 0:
        return 0
    return dcg / idcg


def evaluate(searcher, queries, qrels, k=5, title="Evaluation", verbose=True):
    total_precision = 0
    total_recall = 0
    total_ndcg = 0
    print(f"\n===== {title} =====")
    for i, query in enumerate(queries):
        results = search(searcher, query, top_k=k)
        relevant_docs = qrels[str(i)]
        precision = compute_precision(results, relevant_docs, k)
        recall = compute_recall(results, relevant_docs, k)
        ndcg = compute_ndcg(results, relevant_docs, k)
        total_precision += precision
        total_recall += recall
        total_ndcg += ndcg
        if verbose:
            print("\nQuery:", query)
            print("Relevant passages:", sorted(relevant_docs, key=int))
            print("Retrieved passages:", " ".join(result["id"] for result in results))
            print(f"Precision@{k}: {precision:.4f}")
            print(f"Recall@{k}: {recall:.4f}")
            print(f"NDCG@{k}: {ndcg:.4f}")

    print(f"\nOverall results ({title})")
    print("Total queries:", len(queries))
    print(f"Mean Precision@{k}: {total_precision / len(queries):.4f}")
    print(f"Mean Recall@{k}: {total_recall / len(queries):.4f}")
    print(f"Mean NDCG@{k}: {total_ndcg / len(queries):.4f}")


# Hand-labeled relevant passages for data/sample_leases/sample2.pdf.
# Passage ids come from chunk_pages (150-word chunks, 30-word overlap).
QUERIES = [
    "What happens if I pay rent late?",
    "When does my lease begin?",
    "How much is my monthly rent?",
    "How much is my security deposit?",
    "What utilities am I responsible for?",
    "What is the pet fee?",
    "Can I terminate my lease early?",
    "Can I sublet my apartment?",
    "How much notice do I need before moving out?",
    "Who is responsible for maintenance and repairs?",
]
QRELS = {
    "0": {"3"},
    "1": {"0", "12", "57"},
    "2": {"0", "1", "3", "4", "40"},
    "3": {"0", "1", "6", "48"},
    "4": {"9", "10"},
    "5": {"48"},
    "6": {"42", "43"},
    "7": {"36", "37"},
    "8": {"39", "42"},
    "9": {"15", "17"},
}
# The topic menu uses the same labels: each topic is matched to the question above it covers.
TOPIC_FOR_QUERY = [
    "Late fees",
    "Lease dates",
    "Rent and payment",
    "Security deposit",
    "Utilities",
    "Pets",
    "Early termination",
    "Subletting and roommates",
    "Move-out and notice",
    "Maintenance and repairs",
]


if __name__ == "__main__":
    verbose = "--quiet" not in sys.argv
    lease = LeaseIndex("data/sample_leases/sample2.pdf")
    evaluate(lease.searcher, QUERIES, QRELS, k=5, title="Free-text questions", verbose=verbose)
    topic_queries = [TOPICS[topic] for topic in TOPIC_FOR_QUERY]
    evaluate(lease.searcher, topic_queries, QRELS, k=5, title="Topic menu", verbose=verbose)
