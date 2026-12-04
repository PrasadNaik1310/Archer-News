# Archer

Archer is a news intelligence application built to organize incoming news content into stories and related events. The repository contains a React frontend, a Go API, and a Python service for text embeddings and named-entity extraction.

> **Project status:** Active development. The local Docker setup has been exercised with MongoDB Atlas and the API/embedding service startup. The full ingestion-to-Pinecone workflow is still being validated; treat the integration details below as development setup, not a claim of production readiness.

## Architecture

- **Frontend:** React 19, TypeScript, and Vite.
- **Backend API:** Go with Gin.
- **Persistence:** MongoDB.
- **Vector search:** Pinecone, accessed through the Pinecone Go SDK.
- **Embedding and NLP service:** Python, FastAPI, Sentence Transformers, PyTorch, and spaCy.
- **Containerization:** Docker. The backend Docker image runs the Go API and the internal Python service in one container.
- **Deployment configuration:** A Render Blueprint is included in `render.yaml`.

### Backend services

The Go API exposes these routes:

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Health/status response |
| POST | `/ingest` | Submit text for ingestion |
| GET | `/stories` | List stories |
| GET | `/story/:id` | Retrieve a story |

The Python service runs internally on port `8000`; the Go API listens on port `8080` by default. The Python service is not intended to be exposed as the public application API.

## Prerequisites

For local development, install:

- Docker
- Git
- Node.js and npm (for frontend development)
- A MongoDB connection string (for example, a MongoDB Atlas cluster)
- A Pinecone project, API key, and index host

## Configuration

The backend reads its configuration from environment variables. Create a local `.env` file in the `backend/` directory:

```env
MONGO_URI=mongodb+srv://<username>:<password>@<cluster>/<database>?retryWrites=true&w=majority
PINECONE_API_KEY=<your-pinecone-api-key>
PINECONE_INDEX_HOST=<your-pinecone-index-host>
```

The code accepts `PINECONE_HOST` as a fallback for `PINECONE_INDEX_HOST`, but prefer the latter for consistency with the Render configuration.

Do not commit `.env` files or paste credentials into issues, logs, or source code. The root `.gitignore` excludes `.env`; keep real credentials in your local environment or your deployment provider's secret/environment-variable settings.

### Pinecone index compatibility

The current Go integration uses Pinecone's vector operations (`UpsertVectors` and `QueryByVectorValues`). Configure a standard dense vector index compatible with vector upserts rather than a document-schema index that requires the Pinecone Documents API.

The embedding model used in online mode is `all-MiniLM-L6-v2`, which produces 384-dimensional embeddings. Confirm the metric and any namespace assumptions against the current backend configuration before creating or replacing an index.

## Run the backend with Docker

From the repository root:

```bash
cd backend
docker build -t archer-backend .
docker run --rm -p 8080:8080 --env-file .env archer-backend
```

The container starts:
- the Go API on port `8080`;
- the internal FastAPI embedding/NER service on port `8000`.

The startup script currently defaults `EMBEDDING_MODE` to `precomputed`. In this mode, the service loads the bundled precomputed embedding data; it does not generate embeddings for arbitrary input text. To use Sentence Transformers online embedding mode, add the following to the backend environment:

```env
EMBEDDING_MODE=online
```

The online mode loads `all-MiniLM-L6-v2` and may download model weights the first time it starts. A container run with `--rm` does not preserve downloaded model cache after the container is removed unless you mount a persistent cache volume.

### Verify the API

With the container running, use another terminal:

```bash
curl -i http://localhost:8080/
curl -i http://localhost:8080/stories
```

Submit text for ingestion:

```bash
curl -X POST http://localhost:8080/ingest \
  -H "Content-Type: application/json" \
  -d '{"text":"A news article or report to process."}'
```

A successful health response or an empty stories list only verifies that those endpoints respond. It does not, by itself, prove that ingestion, vector storage, or story aggregation works end to end.

## Run the frontend

From the repository root:

```bash
npm install
npm run dev
```

Create a production frontend build with:

```bash
npm run build
```

Run the linter with:

```bash
npm run lint
```

## Deployment

A Render Blueprint is provided in `render.yaml` for the Docker-based backend service. Configure the following environment variables in Render:

- `MONGO_URI`
- `PINECONE_API_KEY`
- `PINECONE_INDEX_HOST`
- `FRONTEND_ORIGIN`

The Blueprint also sets the public API port and internal embedding-service URL. The frontend can be deployed separately to a static hosting provider; configure its API base URL to point to the deployed backend.

Deployment still requires validating the external database/vector-store network access, service startup/readiness, and the complete ingestion workflow.

## Development notes

- The embedding service supports precomputed and online embedding modes; the Docker startup script defaults to precomputed.
- The Pinecone integration currently uses vector upsert/query operations. A Pinecone index configured for document-schema ingestion is not compatible with those calls.
- Keep secrets outside version control. Rotate any credentials that may have been committed or exposed previously.
- The application is under active development; APIs, data models, and deployment behavior may change.

## License

No license information is currently documented in this repository. Until a license is added, assume the code is not granted an open-source license for reuse.
