# prism-vector

OCI Functions worker for Prizmatic embedding jobs.

The worker is driven by events and writes results back through the main API. It does not connect directly to the application database.

Chunking uses `semantic-text-splitter` with `tiktoken` token counts. Embeddings use PydanticAI's `Embedder` with Gemini embedding models.

## API contract

The worker uses the `/dev` API documented at `https://api.prizmatic.app/dev/docs`:

- `POST /projects/{projectId}/embedding-jobs/claim`
- `PATCH /projects/{projectId}/embedding-jobs/{embeddingJobId}`
- `POST /projects/{projectId}/documents/{documentId}/chunks`
- `POST /projects/{projectId}/documents/{documentId}/chunks/embeddings`
- `PUT /projects/{projectId}/work-items/{itemId}/embedding`

Document jobs append chunks first, then append embeddings using the returned chunk IDs.

## Setup

```bash
uv sync --extra oci
```

Create `.env` from `.env.example` and set `PRISM_API_TOKEN` plus the embedding API key.

## OCI entry point

```text
src/entrypoints/providers/oci_function.py:handler
```

The Dockerfile uses the OCI Python FDK command:

```text
fdk /app/src/entrypoints/providers/oci_function.py handler
```

## Event payloads

Direct job event:

```json
{
  "projectId": "project-uuid",
  "embeddingJobId": "job-uuid",
  "jobType": "document",
  "targetId": "document-uuid",
  "objectName": "projects/project-uuid/documents/document-uuid/source.md",
  "model": "gemini-embedding-001",
  "dimensions": 1536
}
```

Inline document text is also supported:

```json
{
  "projectId": "project-uuid",
  "jobType": "document",
  "targetId": "document-uuid",
  "text": "# Document\n\nContent to chunk and embed."
}
```

Claim mode:

```json
{
  "action": "claim",
  "projectId": "project-uuid",
  "jobTypes": ["document", "work_item"],
  "limit": 10
}
```

OCI Object Storage events are supported when the object name follows this pattern:

```text
projects/{projectId}/documents/{documentId}/...
```

Set `GEMINI_API_KEY` or `GOOGLE_API_KEY` for embeddings. Set `OCI_OBJECT_STORAGE_BUCKET` and `OCI_OBJECT_STORAGE_NAMESPACE`, or let the event provide `bucketName` and `namespace`.

## Source layout

The worker modules are flat under `src/`:

```text
src/
  api_client.py
  chunking.py
  embeddings.py
  event_parser.py
  worker.py
  worker_handler.py
  entrypoints/providers/oci_function.py
```

## Validation

```bash
uv run pytest
```
