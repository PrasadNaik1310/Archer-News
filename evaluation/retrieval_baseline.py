#!/usr/bin/env python3
"""Evaluate a local TF-IDF cosine baseline; not a MiniLM/Pinecone benchmark."""
import json
import math
from collections import defaultdict
from pathlib import Path
from keyless_clustering import DATA, OUT, cosine, make_vectors


def score_query(query, labels, ranking):
    qlabel = labels[query["query_id"]]
    source = query.get("source_article_id")
    ranking = [aid for aid in ranking if aid != source]
    if query["kind"] == "same_event":
        grades = {
            aid: (3 if label["event_id"] == qlabel["event_id"] else
                  1 if label["story_id"] == qlabel["story_id"] else 0)
            for aid, label in labels["__article_labels__"].items()
        }
    else:
        grades = {
            aid: (1 if label["story_id"] == qlabel["story_id"] else 0)
            for aid, label in labels["__article_labels__"].items()
        }
    relevant = {aid for aid, grade in grades.items() if grade > 0 and aid != source}
    row = {"query_id": query["query_id"], "kind": query["kind"]}
    for k in (1, 5, 10):
        found = sum(aid in relevant for aid in ranking[:k])
        row[f"recall@{k}"] = found / len(relevant) if relevant else 0.0
        if k == 5:
            row["precision@5"] = found / 5
    first = next((i + 1 for i, aid in enumerate(ranking) if aid in relevant), None)
    row["mrr"] = 1 / first if first else 0.0

    if query["kind"] == "same_event":
        strict_event_relevant = {
            aid for aid, label in labels["__article_labels__"].items()
            if label["event_id"] == qlabel["event_id"] and aid != source
        }
        for k in (1, 5, 10):
            found = sum(aid in strict_event_relevant for aid in ranking[:k])
            row[f"event_recall@{k}"] = (
                found / len(strict_event_relevant) if strict_event_relevant else 0.0
            )
            if k == 5:
                row["event_precision@5"] = found / 5
        first_event = next(
            (i + 1 for i, aid in enumerate(ranking) if aid in strict_event_relevant),
            None,
        )
        row["event_mrr"] = 1 / first_event if first_event else 0.0

    dcg = sum((2 ** grades[aid] - 1) / math.log2(i + 2)
              for i, aid in enumerate(ranking[:10]))
    ideal = sorted((grade for aid, grade in grades.items() if aid != source), reverse=True)[:10]
    idcg = sum((2 ** grade - 1) / math.log2(i + 2) for i, grade in enumerate(ideal))
    row["ndcg@10"] = dcg / idcg if idcg else 0.0
    return row


def summarize(rows, prefix=""):
    keys = ("recall@1", "recall@5", "recall@10", "precision@5", "mrr", "ndcg@10")
    return {
        f"{prefix}{key}": sum(row[key] for row in rows) / len(rows)
        for key in keys
    }


def summarize_events(rows):
    keys = (
        "event_recall@1", "event_recall@5", "event_recall@10",
        "event_precision@5", "event_mrr",
    )
    return {
        key: sum(row[key] for row in rows) / len(rows)
        for key in keys
    }


def main():
    articles = json.loads((DATA / "article_payloads.json").read_text())["articles"]
    queries = json.loads((DATA / "retrieval_queries.json").read_text())["queries"]
    article_labels = json.loads((DATA / "ground_truth_labels.json").read_text())["labels"]
    query_labels = json.loads((DATA / "retrieval_labels.json").read_text())["labels"]
    all_items = articles + [{"article_id": q["query_id"], "text": q["text"]} for q in queries]
    vectors = make_vectors(all_items)
    doc_vectors = vectors[:len(articles)]
    query_vectors = vectors[len(articles):]
    rows = []
    labels = dict(query_labels)
    labels["__article_labels__"] = article_labels
    for query, vector in zip(queries, query_vectors):
        scores = [(cosine(vector, doc_vectors[i]), a["article_id"])
                  for i, a in enumerate(articles)]
        ranking = [aid for _, aid in sorted(scores, key=lambda x: (-x[0], x[1]))]
        rows.append(score_query(query, labels, ranking))
    groups = defaultdict(list)
    for row in rows:
        groups[row["kind"]].append(row)
    same_event_rows = [row for row in rows if row["kind"] == "same_event"]
    output = {
        "setup": "local TF-IDF cosine baseline; MiniLM and Pinecone not used",
        "metric_scopes": {
            "macro_all": "same-story relevance; same-event and sibling-event documents count",
            "by_query_kind.same_event": "same-story relevance; same-event and sibling-event documents count",
            "strict_same_event_relevance_event_queries": "only same-event documents count",
        },
        "documents": len(articles), "queries": len(queries),
        "macro_all": summarize(rows),
        "by_query_kind": {kind: {"count": len(group), **summarize(group)}
                          for kind, group in groups.items()},
        "same_story_relevance_all_queries": summarize(rows, prefix="same_story_"),
        "strict_same_event_relevance_event_queries": summarize_events(same_event_rows),
        "query_rows": rows,
    }
    output["by_query_kind"]["same_event"]["same_story_relevance"] = summarize(
        groups["same_event"], prefix="same_story_"
    )
    output["by_query_kind"]["same_event"]["strict_same_event_relevance"] = (
        summarize_events(same_event_rows)
    )
    output["by_query_kind"]["same_story"]["same_story_relevance"] = summarize(
        groups["same_story"], prefix="same_story_"
    )
    OUT.mkdir(exist_ok=True)
    (OUT / "retrieval_baseline.json").write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({k: v for k, v in output.items() if k != "query_rows"}, indent=2))


if __name__ == "__main__":
    main()
