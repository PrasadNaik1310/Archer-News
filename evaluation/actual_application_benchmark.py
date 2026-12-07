#!/usr/bin/env python3
"""Run the labeled corpus through the local Archer API, without clustering keys."""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, time as day_time, timezone
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"
RUN_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{5,48}$")


def get_json(url, timeout):
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def post_json(url, body, timeout):
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status


def pairwise_metrics(gold, predicted):
    article_ids = list(gold)
    tp = fp = fn = 0
    for i, first in enumerate(article_ids):
        for second in article_ids[i + 1:]:
            same_gold = gold[first] == gold[second]
            same_prediction = predicted[first] == predicted[second]
            if same_gold and same_prediction:
                tp += 1
            elif not same_gold and same_prediction:
                fp += 1
            elif same_gold and not same_prediction:
                fn += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "article_count": len(article_ids),
        "pairwise_precision": precision,
        "pairwise_recall": recall,
        "pairwise_f1": f1,
        "true_positive_pairs": tp,
        "false_positive_pairs": fp,
        "false_negative_pairs": fn,
    }


def scrape_predictions(api_url, articles, run_id, timeout):
    stories = get_json(f"{api_url.rstrip('/')}/stories", timeout)
    chunks_by_url = {}
    for story_stub in stories:
        story_id = story_stub.get("story_id")
        if not story_id:
            continue
        full = get_json(f"{api_url.rstrip('/')}/story/{story_id}", timeout)
        for entry in full.get("events") or []:
            event = entry.get("event") or {}
            event_id = event.get("event_id")
            final_story_id = event.get("story_id")
            for chunk in entry.get("chunks", []):
                source_url = chunk.get("source_url")
                if source_url and f"/{run_id}/" in source_url:
                    chunks_by_url.setdefault(source_url, []).append({
                        "chunk_id": chunk.get("chunk_id"),
                        "event_id": event_id,
                        "story_id": final_story_id,
                    })

    predictions = {}
    mapping = {}
    for article in articles:
        source_url = article["source_url"]
        chunks = chunks_by_url.get(source_url, [])
        event_ids = {item["event_id"] for item in chunks if item["event_id"]}
        story_ids = {item["story_id"] for item in chunks if item["story_id"]}
        event_prediction = next(iter(event_ids)) if len(event_ids) == 1 else None
        story_prediction = next(iter(story_ids)) if len(story_ids) == 1 else None
        predictions[article["article_id"]] = {
            "event_id": event_prediction,
            "story_id": story_prediction,
        }
        mapping[article["article_id"]] = {
            "chunk_count": len(chunks),
            "event_ids": sorted(event_ids),
            "story_ids": sorted(story_ids),
            "event_unmapped_reason": (
                "no chunks found" if not chunks else
                "chunks resolve to multiple events" if len(event_ids) > 1 else
                "event ID missing" if len(event_ids) == 0 else None
            ),
            "story_unmapped_reason": (
                "no chunks found" if not chunks else
                "chunks resolve to multiple stories" if len(story_ids) > 1 else
                "event StoryID missing" if len(story_ids) == 0 else None
            ),
        }
    return predictions, mapping, len(stories)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", default="http://localhost:8080")
    parser.add_argument("--embedding-url", default="http://localhost:8000")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--mongo-database", required=True)
    parser.add_argument("--pinecone-namespace", required=True)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument(
        "--extract-only",
        action="store_true",
        help="retrieve predictions after a prior completed ingestion pass",
    )
    parser.add_argument(
        "--already-ingested-count",
        type=int,
        help="successful submissions from the prior pass; required with --extract-only",
    )
    parser.add_argument(
        "--previous-ingestion-failure-count",
        type=int,
        default=0,
        help="failed submissions from the prior pass when using --extract-only",
    )
    args = parser.parse_args()
    if not RUN_ID_PATTERN.fullmatch(args.run_id):
        parser.error("--run-id must be a unique lowercase alphanumeric/hyphen ID")
    if args.mongo_database != f"ArcherEval_{args.run_id}":
        parser.error("--mongo-database must equal ArcherEval_<run-id>")
    if args.pinecone_namespace != f"archer-eval-{args.run_id}":
        parser.error("--pinecone-namespace must equal archer-eval-<run-id>")
    if args.extract_only and args.already_ingested_count is None:
        parser.error("--extract-only requires --already-ingested-count")

    articles = json.loads((DATA / "article_payloads.json").read_text())["articles"]
    labels = json.loads((DATA / "ground_truth_labels.json").read_text())["labels"]
    if len(articles) != 160 or len(labels) != 160:
        raise ValueError("Expected the existing 160-article labeled corpus.")

    backend_health = get_json(f"{args.api_url.rstrip('/')}/", args.timeout)
    if backend_health.get("status") != "ok":
        raise RuntimeError("Archer API health check did not report ok.")
    embedding_health = get_json(f"{args.embedding_url.rstrip('/')}/", args.timeout)
    if embedding_health.get("mode") != "online":
        raise RuntimeError("Embedding service health did not report online mode.")
    if embedding_health.get("model") != "all-MiniLM-L6-v2":
        raise RuntimeError("Embedding service health did not report all-MiniLM-L6-v2.")

    for article in articles:
        article["source_url"] = (
            f"https://example.com/archer-evaluation/{args.run_id}/"
            f"{article['article_id']}"
        )

    run_time = datetime.now(timezone.utc).isoformat()
    results = {
        "run_id": args.run_id,
        "started_at_utc": run_time,
        "mongo_database": args.mongo_database,
        "pinecone_namespace": args.pinecone_namespace,
        "backend_health": backend_health,
        "embedding_health": embedding_health,
        "articles_expected": len(articles),
        "ingested_successfully": (
            args.already_ingested_count if args.extract_only else 0
        ),
        "ingestion_failures": [],
        "previous_ingestion_failure_count": (
            args.previous_ingestion_failure_count if args.extract_only else 0
        ),
        "ingestion_mode": "extract-only resume" if args.extract_only else "sequential POST /ingest",
        "predictions": {},
        "mapping": {},
    }
    for index, article in enumerate(articles, start=1):
        if args.extract_only:
            break
        published = datetime.combine(
            date.fromisoformat(article["published_at"]),
            day_time.min,
            tzinfo=timezone.utc,
        )
        payload = {
            "text": article["text"],
            "title": article["title"],
            "publisher": article["publisher"],
            "source_url": article["source_url"],
            "published_at": int(published.timestamp()),
        }
        if {"story_key", "event_key"} & payload.keys():
            raise AssertionError("Clustering keys must not be sent.")
        try:
            status = post_json(
                f"{args.api_url.rstrip('/')}/ingest",
                payload,
                args.timeout,
            )
            if not 200 <= status < 300:
                results["ingestion_failures"].append({
                    "article_id": article["article_id"],
                    "status": status,
                })
            else:
                results["ingested_successfully"] += 1
                print(f"[{index}/160] ingested {article['article_id']}")
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            results["ingestion_failures"].append({
                "article_id": article["article_id"],
                "error_type": type(error).__name__,
            })
            print(
                f"[{index}/160] FAILED {article['article_id']} "
                f"({type(error).__name__})",
                file=sys.stderr,
            )

    predictions, mapping, retrieved_story_count = scrape_predictions(
        args.api_url, articles, args.run_id, args.timeout
    )
    results["predictions"] = predictions
    results["mapping"] = mapping
    results["stories_retrieved"] = retrieved_story_count
    story_gold, story_predicted = {}, {}
    event_gold, event_predicted = {}, {}
    for article in articles:
        article_id = article["article_id"]
        label = labels[article_id]
        prediction = predictions[article_id]
        if prediction["story_id"] is not None:
            story_gold[article_id] = label["story_id"]
            story_predicted[article_id] = prediction["story_id"]
        if prediction["event_id"] is not None:
            event_gold[article_id] = label["event_id"]
            event_predicted[article_id] = prediction["event_id"]
    results["story_pairwise"] = pairwise_metrics(story_gold, story_predicted)
    results["event_pairwise"] = pairwise_metrics(event_gold, event_predicted)
    results["article_mapping"] = {
        "fully_unmapped_articles": sum(
            prediction["story_id"] is None or prediction["event_id"] is None
            for prediction in predictions.values()
        ),
        "story_unmapped_articles": sum(
            prediction["story_id"] is None for prediction in predictions.values()
        ),
        "event_unmapped_articles": sum(
            prediction["event_id"] is None for prediction in predictions.values()
        ),
        "articles_with_multiple_chunks": sum(
            detail["chunk_count"] > 1 for detail in mapping.values()
        ),
        "articles_with_multiple_event_assignments": sum(
            len(detail["event_ids"]) > 1 for detail in mapping.values()
        ),
        "articles_with_multiple_story_assignments": sum(
            len(detail["story_ids"]) > 1 for detail in mapping.values()
        ),
    }
    results["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    results["ingestion_failure_count"] = (
        len(results["ingestion_failures"])
        + results["previous_ingestion_failure_count"]
    )
    RESULTS.mkdir(exist_ok=True)
    result_path = RESULTS / f"actual-clustering-{args.run_id}.json"
    result_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "result_file": str(result_path),
        "ingested_successfully": results["ingested_successfully"],
        "failed": results["ingestion_failure_count"],
        "mapping": results["article_mapping"],
        "story_pairwise": results["story_pairwise"],
        "event_pairwise": results["event_pairwise"],
    }, indent=2))
    if results["ingestion_failure_count"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
