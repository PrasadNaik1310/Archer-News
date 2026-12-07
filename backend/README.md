# Archer Backend — Deployment Notes

The backend is deployed as a single Docker-based Render web service containing:

- **Go API:** public HTTP service on the platform-provided `PORT` (8080 locally by default).
- **Python FastAPI service:** internal embedding and named-entity extraction service on `EMBEDDING_INTERNAL_PORT` (8000 by default).

The Go API calls the Python service at `EMBEDDING_SERVICE_URL`. In this single-container setup, it should point to `http://127.0.0.1:8000`.

## Deploy with Render

The repository includes `render.yaml`, `backend/Dockerfile`, and `backend/scripts/start.sh`.

1. In the Render Dashboard, create a new Blueprint and connect this repository.
2. Render reads `render.yaml` and provisions the backend service.
3. Set the required environment variables in the Render service.

### Environment variables

| Variable | Value / purpose |
|---|---|
| `MONGO_URI` | MongoDB Atlas connection string |
| `PINECONE_API_KEY` | Pinecone API key |
| `PINECONE_INDEX_HOST` | Index host URL copied from the Pinecone console |
| `EMBEDDING_MODE` | Set to `online` for the current deployment |
| `FRONTEND_ORIGIN` | Exact Vercel frontend origin allowed by CORS |

The Blueprint supplies defaults for `PORT`, `EMBEDDING_INTERNAL_PORT`, and `EMBEDDING_SERVICE_URL`. The current `render.yaml` does not declare `EMBEDDING_MODE`, so set it to `online` manually in the Render Dashboard. This is important because `backend/scripts/start.sh` defaults to `precomputed` when the variable is absent.

The deployed service currently uses online mode: MiniLM is loaded by the Python service at runtime and incoming article text is embedded dynamically. This supports arbitrary text rather than limiting ingestion to entries in the checked-in embedding cache.

## Verify the deployment

Replace the base URL below with the HTTPS URL shown for your Render service.

Health check:

```bash
curl -s https://<render-service-url>/
```

Expected response:

```json
{"status":"ok"}
```

List stories:

```bash
curl -s https://<render-service-url>/stories
```

Ingest smoke test:

```bash
curl -s -X POST https://<render-service-url>/ingest \
  -H "Content-Type: application/json" \
  -d '{"text":"A fictional company announces a new research platform"}'
```

This last command writes an article to the connected MongoDB and Pinecone resources. Do not run it against a live database unless you intend to add test data.

Fetch a story after ingestion:

```bash
curl -s https://<render-service-url>/story/<story_id>
```

## Embedding modes

### Online mode — current deployment

```env
EMBEDDING_MODE=online
```

The Python service loads `all-MiniLM-L6-v2` and creates embeddings at runtime. New article text can be embedded without first adding it to a cache. Model loading consumes more memory than precomputed lookup.

### Precomputed mode — optional constrained alternative

```env
EMBEDDING_MODE=precomputed
PRECOMPUTED_EMBEDDINGS_FILE=/app/embedding-service/precomputed_embeddings.json
```

In this mode, the internal `/embed` endpoint looks up embeddings by normalized text in the JSON cache. Text not present in the cache returns HTTP 404. The checked-in cache contains 24 entries; it is not a general-purpose substitute for online embedding.

To create a cache from a JSON input containing a list of strings or a `{"texts": [...]}` object:

```bash
cd backend
python scripts/precompute_embeddings.py \
  --input configs/demo_texts.json \
  --output embedding-service/precomputed_embeddings.json
```

Run the script in an environment with the embedding-service Python dependencies installed. If the cache changes, rebuild and redeploy the Docker image so the updated file is included.

## Seed the demo dataset

From the repository root, with the backend running:

```bash
python3 scripts/seed_demo_data.py --api-url https://<render-service-url> --dry-run
python3 scripts/seed_demo_data.py --api-url https://<render-service-url>
```

The first command validates the synthetic dataset without sending requests. The second submits the dataset to `POST /ingest`. The demo uses explicit `story_key` and `event_key` values; it demonstrates the storage and visualization flow, not keyless clustering quality.

## Common issues

- **MongoDB connection failure:** verify `MONGO_URI` and Atlas network access rules.
- **Pinecone connection failure:** verify `PINECONE_API_KEY`, `PINECONE_INDEX_HOST`, and that the index dimension is 384.
- **Embedding request failure on port 8000:** check the Python service startup logs and verify `EMBEDDING_SERVICE_URL=http://127.0.0.1:8000`.
- **Vercel CORS errors:** set `FRONTEND_ORIGIN` to the exact frontend origin, including the scheme and host.
