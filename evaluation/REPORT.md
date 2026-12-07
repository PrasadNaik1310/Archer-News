# Archer technical evaluation report

## A. Executive summary

Measured a synthetic keyless clustering replay, local lexical retrieval
baseline, content-hash behavior, existing Go tests, and frontend production
build. No production records, deployed services, or credentials were used.

On 160 synthetic reports, the heuristic replay scored story pairwise F1
0.759124 and event pairwise F1 0.993711 in original order. Story partition
agreement across original and shuffled orders averaged 0.777509, showing
meaningful order sensitivity. These are not end-to-end Archer measurements:
vector similarity and entity extraction were simulated because MiniLM, spaCy,
MongoDB, and Pinecone were unavailable locally.

The hash rule recognizes case and whitespace variants, but misses punctuation
changes and small rewrites. Go tests and the frontend production build passed.
MiniLM runtime and isolated ingestion performance were not evaluated.

## B. Results

| Evaluation | Metric | Result | Evaluation setup |
|---|---:|---:|---|
| Story clustering | Pairwise precision / recall / F1 | 0.838710 / 0.693333 / 0.759124 | 160 synthetic reports; keyless heuristic replay; TF-IDF and regex entities simulated |
| Story clustering | ARI / B-cubed F1 | 0.736636 / 0.795349 | Same replay, original order |
| Story clustering | Incorrectly merged / split gold clusters | 2 / 6 | 15 predicted story clusters, original order |
| Event clustering | Pairwise precision / recall / F1 | 1.000000 / 0.987500 / 0.993711 | Same replay, 40 ground-truth events |
| Event clustering | ARI / B-cubed F1 | 0.993591 / 0.995290 | Same replay, original order |
| Event clustering | Incorrectly merged / split gold clusters | 0 / 1 | 41 predicted event clusters, original order |
| Order sensitivity | Shuffled story F1 mean (range) | 0.904348 (0.855072–0.979592) | Three deterministic shuffles; simulated adapters |
| Order sensitivity | Original-to-shuffled partition agreement, story / event F1 | 0.777509 / 0.985026 | Mean across three seeded shuffles |
| Story retrieval | Same-story Recall@5 | 0.329167 | 50 queries; TF-IDF cosine, not MiniLM/Pinecone |
| Story retrieval | Same-story Precision@5 / MRR / nDCG@10 | 1.000000 / 1.000000 / 0.997138 | Graded event queries plus story queries; same-story docs count relevant |
| Story retrieval | Same-story Recall@1 / Recall@10 | 0.065833 / 0.647667 | Same lexical baseline and relevance definition |
| Strict event retrieval | Event Recall@1 / @5 / @10 | 0.333333 / 1.000000 / 1.000000 | 40 event queries; only same-event docs count relevant |
| Strict event retrieval | Event Precision@5 / MRR | 0.600000 / 1.000000 | Same-event docs only; other events in same story are irrelevant |
| Duplicate detection | TP / FP / TN / FN | 4 / 0 / 2 / 2 | Eight labeled variants; hash behavior check |
| Duplicate detection | Precision / recall / F1 | 1.000000 / 0.666667 / 0.800000 | Lowercase + whitespace collapse + SHA-256 |
| Embedding service | p95 / throughput / peak RSS | Not evaluated | Python model dependencies absent; no weights downloaded |
| Ingestion | p95 / throughput / error rate | Not evaluated | No isolated MongoDB/vector stack; deployed API not used |
| Go checks | Existing Go test suite | Passed | GOCACHE redirected to writable /tmp |
| Frontend | Production build | Passed | Offline npm install; JS 486.45 kB (155.64 kB gzip) |

For event queries, same-event documents receive relevance grade 3 and other
documents in the same story grade 1 for the retained graded metrics. The
reported same-story Precision@5 and MRR treat both grades as relevant; same-
story Recall@k measures coverage of that full pool. nDCG uses the grades.
Separate strict event metrics count only grade-3 same-event documents as
relevant; same-story sibling events count as irrelevant for event Precision@5,
Recall@k, and MRR. Do not compare these lexical scores with a MiniLM result.

## C. Methodology

### Dataset

The corpus has 160 fictional article reports, 10 story labels, and 40 event
labels: four events per story and four reports per event. Article payloads and
article-to-story/event ground truth are separate files. Payloads do not contain
story_key or event_key. Reports are controlled variants using four editorial
frames around distinct event facts; they are useful for a mechanics check but
are not representative of open-web news.

### Story and event replay

The replay follows the keyless decision order and thresholds in
backend/internal/processing/pipeline.go:

1. Rank up to five earlier reports by cosine similarity.
2. Reuse the highest-scoring event at score >= 0.8.
3. Reuse a candidate story at score >= 0.7 if entity overlap is nonzero.
4. Otherwise reuse the best accumulated story-entity overlap at >= 0.3, or
   create a new story.

The local replay substitutes corpus-fitted TF-IDF cosine for Pinecone/MiniLM,
a capitalized-phrase extractor for spaCy, and in-memory state for MongoDB. It
does not call the Go pipeline. Treat clustering values as simulated
diagnostics. Synchronize the replay if the Go matching code changes.

Original order ran three times with identical deterministic outputs. Shuffled
orders used seeds 17, 41, and 93. Story pairwise F1 ranged 0.855072–0.979592
for shuffled runs versus 0.759124 in original order. Predicted story
partitions' pairwise F1 agreement with the original averaged 0.777509; event
partition agreement averaged 0.985026.

Final story labels are resolved through each article's event ID and that
event's final story assignment, matching the application relationship where
all chunks attached to an event follow the event's current StoryID. This corpus
produced zero event StoryID reassignments in the three original-order and three
shuffled runs, so the recalculated aggregate story metrics are unchanged. A
regression test explicitly exercises a reassignment and verifies that earlier
articles follow the event into its final story.

Pairwise metrics count article pairs assigned to the same cluster. ARI adjusts
for chance. B-cubed averages per-article precision and recall. A predicted
cluster is an incorrect merge if it contains more than one gold cluster; a gold
cluster is split if it spans multiple predicted clusters.

### Retrieval

The retrieval baseline uses TF-IDF vectors and cosine ranking, not
all-MiniLM-L6-v2. It covers 40 event queries and 10 story queries. Same-event
documents receive grade 3, other documents in the same story grade 1; story
queries treat all remaining documents in their story as relevant. The source
article is excluded from its same-event query. Results are macro-averaged;
nDCG uses graded relevance. Retained metrics use same-story relevance (both
grades count); additional strict event metrics count only grade-3 documents.
Consequently strict event Precision@5 is 0.600000 while same-story
Precision@5 is 1.000000; their MRR values are both 1.000000 because the top
rank is a same-event result for these queries.

### Duplicate behavior

The code lowercases text, collapses whitespace, then compares SHA-256 hashes;
MongoDB also checks exact stored text. The eight hand-labeled variants treat
exact copy, capitalization, whitespace, and line-break changes as the same
article. Punctuation and small rewrites are also positive cases, but are
missed. Two distinct reports are negative cases. This is a small logic check,
not a statistical estimate. There is no semantic duplicate detection.

### Runtime environment

The Linux container reported an Intel Core i5-12450H, 12 logical CPUs, and
about 7.4 GiB RAM. Versions were Python 3.12.3, Go 1.26.3, Node 22.23.5, and
npm 10.9.2. sentence-transformers, torch, spaCy, and FastAPI were unavailable.
No model weights were fetched. mongod was unavailable and Docker daemon access
was denied.

The frontend build passed after locked dependencies were installed from the
existing offline npm cache. Vite warned that caniuse-lite data was nine months
old. No application source files were changed for this evaluation.

## D. Weaknesses discovered

### Matching

- Story partition agreement was 0.777509 across original and shuffled order.
  Story assignment takes the first qualifying similar event, then the best
  entity overlap; ties can depend on repository iteration order.
- Event reuse accepts the top vector candidate at >= 0.8 without entity,
  story, category, or temporal consistency checks. A similar but distinct
  development can be merged.
- Story fallback overlap is asymmetric (shared entities divided by incoming
  entity count), has no category restriction, and uses a 0.3 cutoff. Failed
  entity extraction returns an empty list, removing this signal.
- Vector search is global and unfiltered by category. Reusing an event can
  update its story_id to the newly selected story while its existing chunks
  still point to that event.
- The retrieval baseline is lexical and synthetic; it says nothing about
  MiniLM embeddings or Pinecone ranking.

### Duplicate handling and writes

- Duplicate lookup happens after Processor.ProcessArticle runs NER and one
  embedding request. Unique chunks then get another embedding request in the
  pipeline. This duplicates one embedding call per unique chunk and wastes
  NER/embedding work on exact duplicates.
- Hash normalization ignores capitalization and whitespace only. Punctuation
  changes and rewrites are missed; semantically similar articles are not
  deduplicated.
- MongoDB existence check and insert are separate, with no uniqueness
  constraint shown. Concurrent duplicate requests can both pass the check.
- MongoDB and Pinecone writes are non-transactional. Failures after chunk
  creation can leave an unassociated chunk that retries skip as a duplicate.
  Vector upsert may remain without an event; chunk event assignment can precede
  failed event creation; event creation can precede failed story creation.
  There is no compensation or reconciliation path in the inspected flow.

### Service and tests

- Embedding response status is not checked before JSON decoding. NER request,
  response, and decode errors become an empty entity list.
- Online model initialization occurs at service import. Missing spaCy model
  triggers a shell download whose exit status is ignored before loading again.
- Existing Go tests cover six processing helper functions. There are no tests
  for end-to-end ingestion, database/vector failures, concurrency, embedding
  service behavior, or API validation. No frontend test suite is configured.
- The ingestion handler requires non-empty text but has no explicit maximum
  body size, category validation, publication-time bounds, or source URL
  validation in the inspected code.

## E. Reproducibility

Run from the repository root:

```sh
python3 evaluation/generate_dataset.py
python3 evaluation/keyless_clustering.py > evaluation/results/clustering.json
python3 evaluation/retrieval_baseline.py
python3 evaluation/deduplication.py
python3 -m unittest discover -s evaluation -p 'test_*.py' -v

cd backend
GOCACHE=/tmp/archer-evaluation-go-cache go test ./...
cd ..

npm ci
npm run build
```

In this workspace the frontend dependencies were installed offline with:

```sh
npm ci --offline --no-audit --no-fund --cache /home/prasad/.npm --logs-max=0
```

No embedding latency, RSS, or ingestion throughput command is claimed.
Completing those evaluations requires local model dependencies and an isolated
MongoDB plus Pinecone-compatible vector adapter. Record exact versions,
warmups, request counts, concurrency, failures, and cleanup. Do not use hosted
credentials.

## F. Resume-ready findings

These bullets describe the simulation and must retain those caveats.

- Built a reproducible keyless clustering replay over 160 synthetic reports
  (10 stories, 40 events); the mirrored heuristic scored story pairwise F1
  0.759124 and event pairwise F1 0.993711 with TF-IDF cosine and regex entity
  extraction simulating Pinecone/MiniLM and spaCy.
- Quantified order sensitivity on the same corpus: original-to-shuffled story
  partition agreement averaged pairwise F1 0.777509 over three seeded shuffles;
  event agreement averaged 0.985026.
- Evaluated the lowercase/whitespace SHA-256 duplicate rule on eight labeled
  cases: precision 1.000000, recall 0.666667, and F1 0.800000; it missed
  punctuation and minor-rewrite variants.
- Built a local lexical retrieval baseline with 50 queries over 160 synthetic
  reports; same-story TF-IDF Recall@5 was 0.329167 and strict same-event
  Precision@5 was 0.600000, not a MiniLM result.
