#!/usr/bin/env python3
"""Replay Archer's keyless thresholds with explicitly simulated adapters.

The event/story decision order and thresholds mirror processing/pipeline.go.
MongoDB, Pinecone, MiniLM and spaCy are unavailable here; TF-IDF cosine is a
local stand-in for the vector score, and a conservative capitalized-name
extractor stands in for spaCy. This is a diagnostic harness, not an integration
or production-quality clustering benchmark.
"""
import hashlib
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
OUT = ROOT / "results"
TOKEN = re.compile(r"[a-z0-9]+")
PROPER = re.compile(r"\b(?:[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)?(?:\s+|$)){1,4}")
STOP = {"The", "A", "An", "At", "For", "No", "It", "This", "That", "After", "Before"}


def read_inputs():
    articles = json.loads((DATA / "article_payloads.json").read_text())["articles"]
    labels = json.loads((DATA / "ground_truth_labels.json").read_text())["labels"]
    if len(articles) != len(labels):
        raise ValueError("Article and label counts differ.")
    if any({"story_key", "event_key"} & article.keys() for article in articles):
        raise ValueError("Key fields must not be present in clustering payloads.")
    return articles, labels


def token_counts(text):
    return Counter(TOKEN.findall(text.lower()))


def make_vectors(articles):
    counts = [token_counts(a["text"]) for a in articles]
    df = Counter(word for row in counts for word in row)
    n = len(counts)
    vectors = []
    for row in counts:
        vector = {w: (1 + math.log(count)) * (math.log((n + 1) / (df[w] + 1)) + 1)
                  for w, count in row.items()}
        norm = math.sqrt(sum(x * x for x in vector.values())) or 1
        vectors.append({w: x / norm for w, x in vector.items()})
    return vectors


def cosine(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(k, 0.0) for k, v in a.items())


def extract_entities(text):
    entities = []
    for match in PROPER.finditer(text):
        phrase = " ".join(match.group().split()).strip()
        words = phrase.split()
        if not words or words[0] in STOP:
            continue
        phrase = re.sub(r"[^A-Za-z0-9 '&-]", "", phrase).strip()
        if phrase and phrase not in entities:
            entities.append(phrase)
    return entities


def overlap(a, b):
    if not a or not b:
        return 0.0
    bset = set(b)
    return sum(1 for x in a if x in bset) / len(a)


def cluster_order(articles, vectors, order):
    docs = {a["article_id"]: a for a in articles}
    article_event = {}
    story_entities, event_entities, event_story = {}, {}, {}
    processed = []
    event_reassignment_count = 0
    previously_attached_articles_moved = 0
    for idx in order:
        article = articles[idx]
        aid = article["article_id"]
        entities = extract_entities(article["text"])
        similarities = sorted(
            ((cosine(vectors[idx], vectors[j]), docs[articles[j]["article_id"]]["article_id"])
             for j in processed),
            key=lambda item: (-item[0], item[1]),
        )[:5]
        candidates = []
        for score, neighbor_id in similarities:
            event_id = article_event[neighbor_id]
            candidates.append((score, event_id))

        # Mirrors assignStoryID: candidate event stories at >= .7 plus entity
        # overlap, then best accumulated-story overlap >= .3, else new story.
        chosen_story = None
        for score, event_id in candidates:
            event_story_id = event_story[event_id]
            if score >= 0.7 and overlap(entities, event_entities[event_id]) > 0:
                chosen_story = event_story_id
                break
        if chosen_story is None:
            best = 0.0
            for story_id, known_entities in story_entities.items():
                score = overlap(entities, known_entities)
                if score > best:
                    best, chosen_story = score, story_id
            if best < 0.3:
                chosen_story = f"story-{aid}"

        # Mirrors assignEventID: highest vector score, reused at >= .8,
        # without event/entity/category checks.
        if candidates:
            best_score, best_event = max(candidates, key=lambda item: item[0])
        else:
            best_score, best_event = 0.0, None
        event_id = best_event if best_score >= 0.8 else f"event-{aid}"
        if event_id not in event_entities:
            event_entities[event_id] = []
            event_story[event_id] = chosen_story
        else:
            # The pipeline updates the reused event with the newly selected story.
            if event_story[event_id] != chosen_story:
                event_reassignment_count += 1
                previously_attached_articles_moved += sum(
                    prior_event_id == event_id
                    for prior_event_id in article_event.values()
                )
            event_story[event_id] = chosen_story
        event_entities[event_id] = list(dict.fromkeys(event_entities[event_id] + entities))
        story_entities.setdefault(chosen_story, [])
        story_entities[chosen_story] = list(dict.fromkeys(story_entities[chosen_story] + entities))
        article_event[aid] = event_id
        processed.append(idx)
    diagnostics = {
        "event_reassignment_count": event_reassignment_count,
        "previously_attached_articles_moved": previously_attached_articles_moved,
    }
    return resolve_final_story_ids(article_event, event_story), article_event, diagnostics


def resolve_final_story_ids(article_event, event_story):
    """Resolve each article through its event's final story assignment."""
    return {
        article_id: event_story[event_id]
        for article_id, event_id in article_event.items()
    }


def comb2(n):
    return n * (n - 1) // 2


def pairwise(gold, pred):
    tp = fp = fn = 0
    ids = list(gold)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            gs, ps = gold[a] == gold[b], pred[a] == pred[b]
            tp += gs and ps
            fp += (not gs) and ps
            fn += gs and (not ps)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f1": f, "tp": tp, "fp": fp, "fn": fn}


def ari(gold, pred):
    ids = list(gold)
    table = defaultdict(int)
    rows, cols = Counter(), Counter()
    for aid in ids:
        table[(gold[aid], pred[aid])] += 1
        rows[gold[aid]] += 1
        cols[pred[aid]] += 1
    index = sum(comb2(n) for n in table.values())
    row_pairs = sum(comb2(n) for n in rows.values())
    col_pairs = sum(comb2(n) for n in cols.values())
    total = comb2(len(ids))
    expected = row_pairs * col_pairs / total if total else 0
    maximum = (row_pairs + col_pairs) / 2
    return (index - expected) / (maximum - expected) if maximum != expected else 1.0


def bcubed(gold, pred):
    gold_groups, pred_groups = defaultdict(set), defaultdict(set)
    for aid in gold:
        gold_groups[gold[aid]].add(aid)
        pred_groups[pred[aid]].add(aid)
    precision = recall = 0.0
    for aid in gold:
        common = len(gold_groups[gold[aid]] & pred_groups[pred[aid]])
        precision += common / len(pred_groups[pred[aid]])
        recall += common / len(gold_groups[gold[aid]])
    precision /= len(gold)
    recall /= len(gold)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
    return {"precision": precision, "recall": recall, "f1": f1}


def cluster_errors(gold, pred):
    pred_members, gold_members = defaultdict(set), defaultdict(set)
    for aid in gold:
        pred_members[pred[aid]].add(gold[aid])
        gold_members[gold[aid]].add(pred[aid])
    return {
        "incorrectly_merged_predicted_clusters": sum(len(x) > 1 for x in pred_members.values()),
        "gold_clusters_split_across_predictions": sum(len(x) > 1 for x in gold_members.values()),
        "predicted_cluster_count": len(pred_members),
    }


def main():
    articles, labels = read_inputs()
    vectors = make_vectors(articles)
    gold_story = {aid: item["story_id"] for aid, item in labels.items()}
    gold_event = {aid: item["event_id"] for aid, item in labels.items()}
    order = list(range(len(articles)))
    runs = []
    normal_outputs = []
    for run in range(3):
        story, event, diagnostics = cluster_order(articles, vectors, order)
        normal_outputs.append((story, event))
        runs.append({"run": run + 1, "story": pairwise(gold_story, story),
                     "event": pairwise(gold_event, event),
                     "story_ari": ari(gold_story, story), "event_ari": ari(gold_event, event),
                     "story_bcubed": bcubed(gold_story, story),
                     "event_bcubed": bcubed(gold_event, event),
                     **diagnostics,
                     "story_errors": cluster_errors(gold_story, story),
                     "event_errors": cluster_errors(gold_event, event)})
    shuffled = []
    shuffled_outputs = []
    for seed in (17, 41, 93):
        rng = random.Random(seed)
        shuffled_order = list(order)
        rng.shuffle(shuffled_order)
        story, event, diagnostics = cluster_order(articles, vectors, shuffled_order)
        shuffled_outputs.append((story, event))
        shuffled.append({"seed": seed, "story": pairwise(gold_story, story),
                         "event": pairwise(gold_event, event),
                         "story_ari": ari(gold_story, story), "event_ari": ari(gold_event, event),
                         "story_bcubed": bcubed(gold_story, story),
                         "event_bcubed": bcubed(gold_event, event),
                         "story_errors": cluster_errors(gold_story, story),
                         "event_errors": cluster_errors(gold_event, event),
                         **diagnostics,
                         })
    output = {
        "setup": "heuristic replay; TF-IDF cosine and regex entity extraction simulated",
        "story_resolution": "final story IDs projected through article_event and event_story",
        "dataset_articles": len(articles), "story_count": len(set(gold_story.values())),
        "event_count": len(set(gold_event.values())),
        "dataset_sha256": hashlib.sha256((DATA / "article_payloads.json").read_bytes()).hexdigest(),
        "thresholds": {"event_reuse": 0.8, "story_candidate": 0.7, "story_fallback_overlap": 0.3},
        "normal_order_runs": runs, "shuffled_runs": shuffled,
        "order_agreement": {
            "story_partition_pairwise_f1": [
                pairwise(normal_outputs[0][0], output[0]) for output in shuffled_outputs
            ],
            "event_partition_pairwise_f1": [
                pairwise(normal_outputs[0][1], output[1]) for output in shuffled_outputs
            ],
        }
    }
    OUT.mkdir(exist_ok=True)
    (OUT / "clustering.json").write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
