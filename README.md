# Archer — News Intelligence Platform

[![CI](https://github.com/PrasadNaik1310/Archer-News/actions/workflows/ci.yml/badge.svg)](https://github.com/PrasadNaik1310/Archer-News/actions/workflows/ci.yml)

Archer is a news intelligence application that organizes incoming articles into related stories and events. It combines natural language processing, vector similarity search, and entity-based relationships to turn individual articles into structured, explorable timelines.

Originally built in two days (28–29 March 2026) by a team of four for the **ET Gen AI Hackathon**, Archer was subsequently continued and reworked. Post-hackathon work includes a smaller CPU-only Docker image, content-hash deduplication, explicit story and event keys, a synthetic demo dataset, and deployment of the frontend and backend.

**Live frontend:** https://archer-drab.vercel.app

## Overview

Archer organizes coverage at three levels:

- **Stories:** A broader subject or developing narrative.
- **Events:** Individual developments within a story.
- **Articles:** Source content associated with an event. Article text is stored as one or more chunks.

Users can explore story, entity, and event associations through an interactive graph, follow event timelines, and inspect associated source articles.

## Features

- **Story and event grouping:** Uses vector similarity and entity overlap when explicit keys are not supplied. `story_key` and `event_key` support deterministic assignment. Benchmarked on 160 labeled synthetic reports using the actual Archer pipeline, achieving 0.84529 story-clustering F1 and 0.86192 event-clustering F1.
- **Semantic similarity:** Uses 384-dimensional MiniLM embeddings and Pinecone similarity search.
- **Named entity recognition:** Extracts people, organizations, locations, products, and events using spaCy.
- **Sentiment analysis:** Performs lightweight keyword-based sentiment classification.
- **Duplicate detection:** Uses normalized SHA-256 content hashes and text comparison to avoid repeated persistence.
- **Source attribution:** Stores article titles, publishers, publication dates, and source URLs when supplied.
- **Interactive graph and timelines:** Visualizes story/entity/event associations and presents events chronologically with their associated articles.

## Architecture

Archer has a React frontend, a Go API, and a Python NLP service. The Go API communicates with MongoDB Atlas and Pinecone, and calls the Python service for embeddings and named-entity extraction.

```text
                 React Frontend
                (Vite + Zustand)
                       |
                       | HTTP / REST
                       |
                  Go API (Gin)
                       |
          +------------+------------+
          |            |            |
       MongoDB      Pinecone     Python FastAPI
       Atlas        Vector DB       |
                                  +-- MiniLM
                                  +-- spaCy NER
```

The current Render deployment runs the Go API and Python service in one Docker container. The Python service listens on an internal port; the Go API is exposed publicly.

### Technology Stack

| Component | Technology |
|---|---|
| Frontend | React 19, JavaScript, Vite |
| State management | Zustand |
| Graph visualization | React Flow |
| Styling | Tailwind CSS |
| Backend API | Go, Gin |
| Database | MongoDB Atlas |
| Vector database | Pinecone |
| Embeddings | Sentence Transformers, all-MiniLM-L6-v2 |
| NLP / NER | Python, FastAPI, spaCy |
| ML runtime | PyTorch (CPU-only) |
| Containerization | Docker |
| Frontend deployment | Vercel |
| Backend deployment | Render |

## Data Model

### Story

A broader news narrative. Important fields: `story_id`, `story_key`, `title`, `category_id`, `entities`, `created_at`, `updated_at`.

### Event

An individual development within a story. Important fields: `event_id`, `event_key`, `story_id`, `summary`, `entities`, `sentiment`, `timestamp`.

### Chunk

A segment of article text. Longer articles are divided into multiple chunks. Important fields: `chunk_id`, `event_id`, `content_hash`, `text`, `summary`, `entities`, `sentiment`, `embedding_id`, `title`, `publisher`, `source_url`, `published_at`.

## Ingestion Pipeline

Articles enter through the Go ingestion API.

1. **Chunking:** Article text is divided into chunks of up to 80 words.
2. **Text analysis:** Python spaCy extracts named entities. Go code performs keyword-based sentiment classification and creates a text-derived summary using the first 100 bytes of each chunk.
3. **Embedding generation:** In online mode, Sentence Transformers and `all-MiniLM-L6-v2` generate a 384-dimensional embedding.
4. **Duplicate check:** Archer calculates a normalized SHA-256 hash and checks existing MongoDB chunks. A duplicate chunk is skipped.
5. **Vector storage and retrieval:** For a new chunk, its embedding is stored in Pinecone and used to find similar chunks.
6. **Story assignment:** The pipeline selects an existing story or creates one. An explicit `story_key` takes priority; otherwise, vector candidates and entity overlap are used.
7. **Event assignment:** The chunk is assigned to an event within the selected story. An explicit `event_key` takes priority; otherwise, vector similarity is used.
8. **Aggregation:** The event aggregates the new chunk's summary, entities, and sentiment. The story's entity list and available story metadata are updated separately.

The current implementation requests an embedding during initial chunk processing and requests it again when persisting a new chunk's vector. This redundant inference is a known optimization opportunity.

### Deterministic Story and Event Assignment

- `story_key` identifies the story cluster.
- `event_key` identifies an individual event within that story.

Both keys must be supplied together or omitted together. When present, they take priority over similarity-based matching. A new `story_key` creates a story; a new `event_key` creates an event within that story. Without explicit keys, heuristic similarity and entity-overlap matching is used.

**The bundled demo dataset is ingested with explicit keys.** Its story and event grouping is predetermined by those keys. The demo demonstrates ingestion, entity extraction, storage, graph rendering, and timelines; it does not demonstrate clustering accuracy.

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API health check |
| POST | `/ingest` | Ingest an article |
| GET | `/stories` | Retrieve all stories |
| GET | `/story/:id` | Retrieve a story with its events and chunks |

### Example: Article Ingestion

This is a synthetic example; the source URL is illustrative.

```http
POST /ingest
Content-Type: application/json
```

```json
{
  "text": "Asterion released its Orion research model...",
  "title": "Asterion releases Orion",
  "story_title": "Asterion expands its Orion platform",
  "story_key": "tech-asterion-orion",
  "event_key": "tech-asterion-orion-release",
  "publisher": "Example News Desk",
  "source_url": "https://example.com/article",
  "published_at": 1790121600,
  "category_id": "cat-tech"
}
```

## Demo Dataset

The synthetic dataset in `scripts/seed_data.json` covers eight domains: Corporate Governance, Markets & Finance, Tech & AI, Global Geopolitics, Climate & Energy, Biotech & Health, Consumer Trends, and Media & Entertainment.

Each domain contains one story with six events and one article per event: **8 stories, 48 events, and 48 articles**. Each demo article fits within the 80-word chunk limit, so this dataset produces 48 article chunks.

The dataset uses fictional organizations, publishers, and events. Source URLs point to `example.com`; these are not live news reports or independently verified reporting. `scripts/seed_demo_data.py` submits the dataset through `POST /ingest` with explicit story and event keys.

## Local Development

### Prerequisites

- Docker
- Node.js 22 and npm
- MongoDB Atlas account and a database URI
- Pinecone account and an index configured for 384-dimensional vectors

Go 1.25.8 and Python 3.11 are needed only when running backend components outside the provided Docker image.

### Configure environment variables

Copy the template and fill in your own values:

```bash
cp .env.example .env
```

At minimum, configure `MONGO_URI`, `PINECONE_API_KEY`, `PINECONE_INDEX_HOST`, `EMBEDDING_MODE=online`, `FRONTEND_ORIGIN=http://localhost:5173`, and `VITE_API_BASE_URL=http://localhost:8080`.

The values in `.env.example` are placeholders. Replace them with your own service credentials and endpoints. Never commit a populated `.env` file.

### Run the backend

From the repository root:

```bash
docker build -t archer-backend ./backend
docker run --rm -p 8080:8080 --env-file .env archer-backend
```

The container starts the Go API on port 8080 by default and the Python FastAPI service on internal port 8000. Set `EMBEDDING_MODE=online` explicitly: the Docker startup script otherwise defaults to `precomputed`.

### Embedding modes

**Online mode** (`EMBEDDING_MODE=online`) loads `all-MiniLM-L6-v2` and generates embeddings dynamically. It supports arbitrary article text, but requires the model to load in the running container and uses more memory than precomputed lookup.

**Precomputed mode** (`EMBEDDING_MODE=precomputed`) loads embeddings from `backend/embedding-service/precomputed_embeddings.json`. The checked-in cache contains 24 entries. Only text whose normalized form exists in the cache can be embedded; other text receives HTTP 404 from the internal embedding service. This is an optional constrained alternative, not the mode used by the current Render deployment.

### Seed the demo dataset

With the backend running:

```bash
python3 scripts/seed_demo_data.py --api-url http://localhost:8080 --dry-run
python3 scripts/seed_demo_data.py --api-url http://localhost:8080
```

The first command validates the dataset without sending requests. The second submits all 48 demo articles. Use `--category cat-tech` to submit one category.

### Run the frontend

Set `VITE_API_BASE_URL=http://localhost:8080` in the root `.env` file, then run:

```bash
npm ci
npm run dev
```

Production build and lint:

```bash
npm run build
npm run lint
```

### Tests and CI

Run the backend build and tests:

```bash
cd backend
go build ./...
go test ./...
```

The current Go tests are unit tests for pipeline helpers, including event assignment, entity overlap, entity/summary/sentiment merging, and content hashing. There are no integration tests. GitHub Actions (`.github/workflows/ci.yml`) runs the Go build and tests and the frontend production build on pushes and pull requests. The workflow does not currently run the frontend linter.

## Deployment

The current deployment uses a Vercel frontend and a single Render Docker service for the Go API and Python embedding/NER service.

### Backend — Render

The deployed Render service uses **`EMBEDDING_MODE=online`**. The Python service loads MiniLM in the container and generates embeddings dynamically for incoming article text. The deployment is therefore not restricted to the 24 texts in the checked-in precomputed cache.

Configure these variables in the Render service:

| Variable | Purpose |
|---|---|
| `MONGO_URI` | MongoDB Atlas connection string |
| `PINECONE_API_KEY` | Pinecone API key |
| `PINECONE_INDEX_HOST` | Index host URL copied from the Pinecone console |
| `EMBEDDING_MODE` | Set to `online` |
| `FRONTEND_ORIGIN` | Exact Vercel frontend origin allowed by CORS |
| `EMBEDDING_INTERNAL_PORT` | Internal Python service port; defaults to 8000 |
| `EMBEDDING_SERVICE_URL` | Internal Python service URL; defaults to `http://127.0.0.1:8000` |

The current `render.yaml` declares the database, Pinecone, CORS, and internal service variables, but does not declare `EMBEDDING_MODE`. Set `EMBEDDING_MODE=online` in the Render dashboard and verify it remains set after Blueprint changes or service recreation. The startup script defaults to `precomputed` when this variable is absent.

The Go API health check is available at `/`; the Render Blueprint uses this path.

### Frontend — Vercel

The frontend is deployed at https://archer-drab.vercel.app. Set `VITE_API_BASE_URL` in the Vercel project environment variables to the base HTTPS URL of the Render backend service. Do not append an API route such as `/stories`. Redeploy the frontend after changing environment variables.

## Current Limitations

Archer is a working prototype, not a production-ready news intelligence service.

- The demonstration dataset is synthetic and its grouping is key-driven; there is no live news-provider integration.
- Clustering has been benchmarked on a controlled synthetic corpus; performance on real-world news data has not yet been measured.
- Summary generation uses the first 100 bytes of chunk text rather than an LLM-generated summary.
- Sentiment classification is keyword-based and should not be treated as authoritative.
- spaCy NER can produce false positives and miss relevant entities.
- Similarity-based story and event matching is heuristic when explicit identifiers are not supplied.
- The ingestion endpoint has no authentication or rate limiting. CORS configuration is not a substitute.
- Duplicate detection prevents repeated persistence in sequential ingestion, but concurrency-safe idempotency has not been established.
- Writes across MongoDB and Pinecone are not transactional.
- The current ingestion path requests an embedding twice for each new chunk; this should be reduced to one request.

## Security Notes

- Keep MongoDB connection strings and Pinecone credentials in environment variables.
- Use restricted database credentials where possible.
- Do not expose the ingestion endpoint publicly without authentication and rate limiting.
- Do not use synthetic publisher names or demonstration URLs as evidence of real-world reporting.

## Contributors

Built at the ET Gen AI Hackathon (March 2026). Roles are summarized from the repository's commit history.

| Contributor | Contribution |
|---|---|
| [PrasadNaik1310](https://github.com/PrasadNaik1310) | Ingestion pipeline (chunking, entity and embedding calls, event and story assignment, deduplication), Python embedding/NER service, API wiring, Docker and Render deployment; post-hackathon work (synthetic dataset, story/event keys, image-size reduction, documentation) |
| Aditi | MongoDB data layer, data models, story endpoints |
| [NiyatiPriyani](https://github.com/NiyatiPriyani) | Pinecone vector repository |
| [prashVerse](https://github.com/prashVerse) | React frontend (graph, timeline, UI) |

## License

No license file is currently included in the repository.
