# Archer evaluation harness

This folder contains a deterministic synthetic benchmark separate from the
demo seed data. It never calls the deployed API, MongoDB, Pinecone, or uses
credentials. The article payload file contains no story_key or event_key;
ground truth is stored separately.

## Dataset

Run python3 evaluation/generate_dataset.py from the repository root. It
produces:

- data/article_payloads.json: 160 synthetic article reports, with 10 distinct
  story narratives, 4 events per story, and 4 reports per event.
- data/ground_truth_labels.json: article-to-story and article-to-event labels.
- data/retrieval_queries.json: 40 event queries and 10 story queries.
- data/retrieval_labels.json: separate query relevance labels.

All organizations and events are fictional. Reports use four editorial frames
around distinct event facts. They are controlled synthetic examples, not
externally authored news or a representative sample of live coverage.

## Keyless clustering replay

```sh
python3 evaluation/generate_dataset.py
python3 evaluation/keyless_clustering.py > evaluation/results/clustering.json
```

The replay follows the decision order and thresholds in
backend/internal/processing/pipeline.go: top five candidate matches, event
reuse at similarity >= 0.8, story reuse from a candidate at >= 0.7 with entity
overlap, then story fallback overlap >= 0.3. It does not invoke the Go pipeline
or connect to MongoDB/Pinecone. MiniLM similarity is replaced by a local
corpus-fitted TF-IDF cosine score; spaCy entities are replaced by a
capitalized-phrase extractor; repository state is held in memory. These numbers
compare the heuristic under a controlled replay, not Archer's end-to-end or
deployed clustering quality.

The script runs the original input order three times and three seeded shuffles.
Repeated original-order runs are deterministic. Partition agreement compares
predicted same-cluster pairs between the original order and each shuffled order.

## Retrieval baseline

```sh
python3 evaluation/retrieval_baseline.py
```

The output retains graded same-story relevance metrics and separately reports
strict event-query metrics where only same-event documents count as relevant.
Precision@5 and MRR are named under their relevance scope in the result JSON.

## Replay regression test

```sh
python3 -m unittest discover -s evaluation -p 'test_*.py' -v
```

This guards final story projection: all earlier reports attached to an event
must resolve to the event's final StoryID if that event is reassigned.

This evaluates 50 labeled queries over the 160 article bodies using local
TF-IDF cosine. Same-event queries grade same-event documents highest and other
documents in the same story as lower relevance; story queries treat all other
documents in the target story as relevant. The source document is excluded for
same-event queries. This is not an all-MiniLM or Pinecone benchmark.

## Content-hash behavior check

```sh
python3 evaluation/deduplication.py
```

This applies the same lowercase plus whitespace-collapse normalization used by
hashContent, followed by SHA-256. The eight labeled variants are diagnostic;
they do not estimate field prevalence. MongoDB lookup, concurrent requests,
and semantic duplicate detection are not exercised.

## Backend and frontend checks

```sh
cd backend
GOCACHE=/tmp/archer-evaluation-go-cache go test ./...
cd ..
npm ci
npm run build
```

Embedding-service measurements require online dependencies, all-MiniLM-L6-v2,
and en_core_web_sm installed locally. No model was downloaded for this
evaluation. Ingestion integration/throughput requires isolated MongoDB,
Pinecone-compatible vector storage, and the local embedding service; do not
load hosted credentials for this harness.

Generated data and results live under this directory. REPORT.md records
measured values, limitations, and code-audit findings.
