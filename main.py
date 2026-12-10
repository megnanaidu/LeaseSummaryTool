"""Command-line version of the Apartment Lease Summary Tool.
For the web version, run:  streamlit run app.py"""
import os

from pipeline import LeaseIndex
from topics import TOPICS

TOPIC_NAMES = list(TOPICS)


def print_summary(summary, results, show_passages=True):
    print("\nSummary:")
    if not summary:
        print("No relevant information found. Try different wording or pick a topic.")
    for sentence in summary:
        print(f"- {sentence['text']} (Page {sentence['page']}, {sentence['section'] or 'no section'})")
    if show_passages:
        print("\nSupporting passages:")
        for result in results[:3]:
            print(f"\n[Passage {result['id']} | Page {result['page']} | score {result['score']:.2f}]")
            print(result["contents"])


def print_topics():
    print("\nTopics:")
    for number, name in enumerate(TOPIC_NAMES, start=1):
        print(f"  {number:2}. {name}")


def main():
    print("Apartment Lease Summary Tool")
    try:
        input_file = input("Enter lease PDF path: ").strip().strip("'\"").replace("\\ ", " ")
    except (EOFError, KeyboardInterrupt):
        return
    if not os.path.isfile(input_file):
        print("File not found.")
        return

    print("\nProcessing lease...")
    try:
        lease = LeaseIndex(input_file)
    except ValueError as error:
        print(error)
        return

    print("\nLease processed successfully.")
    print("Total pages:", len(lease.pages))
    print("Total passages:", len(lease.passages))
    print("\nType a question, a topic number, 'topics' to list topics, 'all' for a full summary, or 'exit' to quit.")
    print_topics()

    while True:
        try:
            query = input("\nEnter your question or topic number: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not query:
            continue
        if query.lower() in ("exit", "quit"):
            break
        if query.lower() == "topics":
            print_topics()
        elif query.lower() == "all":
            for name in TOPIC_NAMES:
                summary, results = lease.topic(name)
                print(f"\n=== {name} ===")
                print_summary(summary, results, show_passages=False)
        elif query.isdigit() and 1 <= int(query) <= len(TOPIC_NAMES):
            name = TOPIC_NAMES[int(query) - 1]
            print(f"\n=== {name} ===")
            summary, results = lease.topic(name)
            print_summary(summary, results)
        else:
            summary, results = lease.ask(query)
            print_summary(summary, results)


if __name__ == "__main__":
    main()
