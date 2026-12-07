# Archer — News Intelligence Platform

Archer is a news intelligence application that organizes incoming articles into related stories and events. It combines natural language processing, vector similarity search, and entity-based relationships to turn individual news articles into structured, explorable timelines.

Originally built in two days (28–29 March 2026) by a team of four for the **ET Gen AI Hackathon**. It was later continued and reworked in this repository: a smaller Docker image, content-hash deduplication, explicit story and event keys, a synthetic demo dataset, and a cleaned-up codebase. See [Contributors](#contributors).

<!-- Add a screenshot of the entity graph here: ![Archer entity graph](docs/graph.png) -->
<!-- Add live demo links here once confirmed: frontend (Vercel) and API (Render) -->

## Overview

Traditional news applications present articles as isolated pieces of content. Archer takes a different approach: it attempts to connect related coverage and organize it into a broader narrative.

The application uses three levels of organization:

- **Stories:** The broader subject or developing narrative.
- **Events:** Individual developments within a story.
- **Articles:** Source content associated with each event.

Users can explore story relationships through an interactive entity graph, follow event timelines, and inspect the original source articles.

## Features

- **Story and event grouping:** Groups related articles into events and stories using vector similarity and entity overlap when no explicit keys are supplied, or deterministically using `story_key` and `event_key` (see [Deterministic Story and Event Assignment](#deterministic-story-and-event-assignment)). Clustering quality has not been measured.
- **Semantic similarity:** Uses 384-dimensional MiniLM embeddings and Pinecone similarity search to identify related content.
- **Named entity recognition:** Extracts people, organizations, locations, products, and events using spaCy.
- **Sentiment analysis:** Performs lightweight keyword-based sentiment classification.
- **Duplicate detection:** Uses normalized SHA-256 content hashes and text comparison to avoid duplicate persistence.
- **Source attribution:** Retains article titles, publishers, publication dates, and source URLs.
- **Interactive knowledge graph:** Visualizes relationships between stories, entities, and events.
- **Timeline exploration:** Presents events chronologically with access to their associated articles.

## Architecture

Archer uses a React frontend, a Go backend, and a Python NLP service.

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

Archer uses three primary data models.

### Story

Represents a broader news narrative.

Important fields: `story_id`, `story_key`, `title`, `category_id`, `entities`, `created_at`, `updated_at`.

### Event

Represents an individual development within a story.

Important fields: `event_id`, `event_key`, `story_id`, `summary`, `entities`, `sentiment`, `timestamp`.

### Chunk

Represents an article or an individual text segment extracted from an article.

Important fields: `chunk_id`, `event_id`, `content_hash`, `text`, `summary`, `entities`, `sentiment`, `embedding_id`, `title`, `publisher`, `source_url`, `published_at`.

## Ingestion Pipeline

Articles enter the application through the Go ingestion API.

1. **Article processing:** Incoming text is divided into chunks of up to 80 words.
2. **NLP processing:** The Python service extracts named entities using spaCy, and the pipeline performs keyword-based sentiment classification.
3. **Embedding generation:** Sentence Transformers generates a 384-dimensional embedding using `all-MiniLM-L6-v2`.
4. **Duplicate detection:** Archer calculates a normalized SHA-256 hash and checks existing MongoDB chunks.
5. **Vector persistence:** New embeddings are stored in Pinecone.
6. **Event assignment:** Articles are associated with existing or new events using vector similarity, or an explicit event identifier.
7. **Story assignment:** Events are associated with existing or new stories using entity overlap, similarity, or an explicit story identifier.
8. **Aggregation:** Event summaries, entities, and sentiment are updated as additional articles are associated with an event.

### Deterministic Story and Event Assignment

Archer supports two explicit ingestion identifiers:

- `story_key`: Identifies the story cluster an article belongs to.
- `event_key`: Identifies the individual event within that story.

When supplied together, these identifiers take priority over similarity-based matching. Both must be supplied together or omitted together. For requests without explicit identifiers, the similarity and entity-overlap matching logic is used.

**The bundled demo dataset is ingested with explicit keys.** Its story and event grouping is therefore predetermined by those keys. The demo shows storage, entity extraction, the graph, and timelines. It does not demonstrate clustering accuracy.

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API health/status |
| POST | `/ingest` | Ingest an article |
| GET | `/stories` | Retrieve all stories |
| GET | `/story/:id` | Retrieve a story with its events and chunks |

### Example: Article Ingestion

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

Archer includes a synthetic demonstration dataset (`scripts/seed_data.json`) covering eight domains: Corporate Governance, Markets & Finance, Tech & AI, Global Geopolitics, Climate & Energy, Biotech & Health, Consumer Trends, and Media & Entertainment.

Each domain contains one story with six events and one article per event: **8 stories, 48 events, 48 articles**.

The dataset uses fictional organizations, publishers, and events. Source URLs point to `example.com`. These are not live news reports or independently verified reporting. `scripts/seed_demo_data.py` submits the dataset through `POST /ingest`.

## Local Development

### Prerequisites

- Go 1.25.8 or compatible toolchain
- Python 3.11
- Docker
- Node.js and npm
- MongoDB Atlas account
- Pinecone account and a compatible index (384 dimensions)

### Environment Variables

Copy `.env.example` to `.env` in the repository root and fill in the values:

```env
MONGO_URI=<mongodb-atlas-connection-string>
PINECONE_API_KEY=<pinecone-api-key>
PINECONE_INDEX_HOST=<pinecone-index-host>
EMBEDDING_MODE=online
FRONTEND_ORIGIN=http://localhost:5173
```

Optional (the startup script uses these defaults):

```env
EMBEDDING_INTERNAL_PORT=8000
EMBEDDING_SERVICE_URL=http://127.0.0.1:8000
```

Never commit `.env` files or expose database credentials and API keys.

### Run the Backend

```bash
docker build -t archer-backend ./backend
docker run --rm -p 8080:8080 --env-file .env archer-backend
```

The container starts the Go API on port `8080` (or the port supplied by the platform) and the Python FastAPI service on internal port `8000`. The CPU-only PyTorch build keeps the image around 580 MB (down from about 3.3 GB).

### Embedding Modes

**Online mode** (`EMBEDDING_MODE=online`): loads `all-MiniLM-L6-v2` and generates embeddings dynamically. Supports arbitrary article text.

**Precomputed mode** (`EMBEDDING_MODE=precomputed`): loads embeddings from a JSON cache. Only text present in the cache can be embedded; anything else returns HTTP 404. The Docker startup script defaults to this mode unless overridden.

### Seed the Demo Dataset

With the backend running in online mode:

```bash
python scripts/seed_demo_data.py
```

### Run the Frontend

Set `VITE_API_BASE_URL` (for example `http://localhost:8080`) in `.env.local`, then:

```bash
npm install
npm run dev
```

Production build and lint:

```bash
npm run build
npm run lint
```

### Tests and CI

```bash
cd backend
go build ./...
go test ./...
```

The tests (`backend/internal/processing/pipeline_test.go`) are unit tests for the pure pipeline helpers: event assignment, entity overlap, entity/summary/sentiment merging, and content hashing. They pass as of 7 December 2026. There are no integration tests. GitHub Actions (`.github/workflows/ci.yml`) runs the Go build and tests and the frontend build on every push.

## Deployment

### Deployment Model

The Render free tier cannot run the PyTorch/MiniLM NLP service in online mode. The demo dataset was therefore ingested locally in online mode (spaCy entities and MiniLM embeddings generated on a laptop) into the same MongoDB Atlas database and Pinecone index that the deployed API reads from. The deployed instance serves that data. Its precomputed mode only embeds the 24 cached texts, so ingesting arbitrary new articles on the deployed instance is not supported. To ingest your own text, run the stack locally with `EMBEDDING_MODE=online`.

### Backend — Render

The Docker-based backend runs the Go API and the Python NLP service in the same container. Configure these variables in Render: `MONGO_URI`, `PINECONE_API_KEY`, `PINECONE_INDEX_HOST`, `EMBEDDING_MODE`, `FRONTEND_ORIGIN`.

### Frontend — Vercel

```env
VITE_API_BASE_URL=https://<your-render-service>.onrender.com
```

Redeploy the frontend after changing environment variables.

## Current Limitations

Archer is a working prototype, not a production-ready news intelligence service.

- The demonstration dataset is synthetic and its grouping is key-driven; there is no live news-provider integration.
- Clustering quality on keyless ingestion has not been measured.
- Summary generation uses a text-derived prefix rather than an LLM-generated summary.
- Sentiment classification is keyword-based and should not be treated as authoritative.
- spaCy NER can produce false positives and miss relevant entities.
- Similarity-based story and event matching is heuristic when explicit identifiers are not supplied.
- The ingestion endpoint has no authentication or rate limiting. CORS configuration is not a substitute.
- Duplicate detection prevents repeated persistence in sequential ingestion, but concurrency-safe idempotency has not been established.
- Writes across MongoDB and Pinecone are not transactional.

## Security Notes

- Keep MongoDB connection strings and Pinecone credentials in environment variables.
- Use restricted database credentials where possible.
- Do not expose the ingestion endpoint publicly without authentication and rate limiting.
- Do not use synthetic publisher names or demonstration URLs as evidence of real-world reporting.

## Contributors

Built at the ET Gen AI Hackathon (March 2026). Roles are taken from the commit history.

| Contributor | Contribution |
|---|---|
| [PrasadNaik1310](https://github.com/PrasadNaik1310) | Ingestion pipeline (chunking, entity and embedding calls, event and story assignment, deduplication), Python embedding/NER service, API wiring, Docker and Render deployment; post-hackathon work (synthetic dataset, story/event keys, image-size reduction, documentation) |
| Aditi | MongoDB data layer, data models, story endpoints |
| [NiyatiPriyani](https://github.com/NiyatiPriyani) | Pinecone vector repository |
| [prashVerse](https://github.com/prashVerse) | React frontend (graph, timeline, UI) |

## License

No license is currently included in the repository. All rights are reserved unless a license is added explicitly.
