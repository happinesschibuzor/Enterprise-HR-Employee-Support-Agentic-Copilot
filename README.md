# Enterprise HR Policy & Employee Support Copilot

An FDE (Forward Deployed Engineering) demonstration of an employee-support assistant that answers HR questions from a private company knowledge base first, checks whether the evidence is sufficient, and uses public web search only as a fallback. The application exposes a browser-based chat, an upload flow for HR documents, and a visible trace of the agent's decisions.

> **Demo notice:** The documents in `data/sample_kb/` are illustrative sample content for “PeoplePrime Technologies.” They are not real company policy and must not be used to make employment decisions. Replace them with approved, current, organization-specific material before any pilot.

## What it does

- Accepts natural-language HR and employee-support questions in a web chat.
- Routes greetings to a short direct response; routes policy questions to private knowledge retrieval.
- Retrieves relevant chunks from Pinecone and grades whether they are sufficient to answer.
- Uses Tavily public search when private evidence is weak; labels external answers as public information that HR should validate.
- Rewrites and retries an evidence-poor question once by default, then returns an explicit insufficient-evidence response when it still cannot answer confidently.
- Returns source labels/links and a human-readable LangGraph trace with the answer.
- Accepts PDF, TXT, Markdown, and DOCX uploads for indexing.
- Records successful chat questions, selected source, and workflow trace in a local SQLite audit database.

## Architecture

```text
Browser (HTML/CSS/JavaScript)
          │
          ├── POST /api/chat ── FastAPI ── LangGraph workflow
          │                               ├── OpenAI: routing, grading, answer generation
          │                               ├── Pinecone: private HR knowledge retrieval
          │                               └── Tavily: public web fallback
          │
          └── POST /api/ingest ─ FastAPI ── load → split → embed → Pinecone

Successful chat requests ── SQLite audit log
```

### Question workflow

1. An OpenAI model routes the question to the private-knowledge path or the direct-response path.
2. The private path retrieves the configured number of chunks from the Pinecone namespace.
3. An evidence grader chooses a private-KB answer when the retrieved content is sufficient.
4. If private evidence is weak, Tavily search runs and its evidence is graded.
5. If web evidence is also weak, the question is rewritten and retrieval is retried up to `MAX_RETRIES`; otherwise, the app returns an insufficient-evidence response.
6. The answer, source, citations, and trace are returned to the browser. Successful chat requests are also written to SQLite.

The current splitter uses 900-character chunks with 120 characters of overlap. PDF, TXT, and Markdown files use LangChain loaders; DOCX files are read from their paragraphs.

## Repository layout

| Path | Purpose |
| --- | --- |
| `app/main.py` | FastAPI application, static assets, home page, and audit initialization |
| `app/api/routes.py` | Health, chat, and protected document-ingestion endpoints |
| `app/rag/workflow.py` | LangGraph routing, retrieval, evidence grading, fallback, and response generation |
| `app/rag/vectorstore.py` | OpenAI embeddings and Pinecone index/vector-store access |
| `app/rag/state.py` | Typed workflow state and structured router/grader outputs |
| `app/services/ingestion.py` | File loading and text chunking |
| `app/services/audit.py` | SQLite query-audit table and writes |
| `app/core/config.py` | Application settings and defaults |
| `data/sample_kb/` | Illustrative HR handbook and operations runbook |
| `uploads/` | Local copies of files uploaded through the API |
| `templates/`, `static/` | Chat UI, styling, and browser-side behavior |
| `ingest_sample_kb.py` | Index all files from the configured sample knowledge-base directory |
| `run.py` | Local development server entry point |

## Requirements

- Python 3.10 or later (Python 3.11 is a practical starting point).
- An OpenAI API key.
- A Pinecone API key and a Pinecone account that can create serverless indexes.
- A Tavily API key for the public-web fallback. It is only needed when the workflow reaches that fallback.

## Local setup

Run these commands from the repository root.

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell prevents activation, either follow your organization's policy for local scripts or invoke the environment's Python directly as `.\.venv\Scripts\python.exe`.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Create a `.env` file in the repository root and provide the credentials and settings described below. `.env` files are ignored by Git; do not commit credentials.

Start the app:

```bash
python run.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). FastAPI's interactive API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs), and the health endpoint is [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health).

## Docker

Create `.env` as described in [Configuration](#configuration), then build and start the service from the repository root:

```bash
docker compose up --build -d
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) on the host. View logs and stop the service with:

```bash
docker compose logs -f app
docker compose down
```

The Compose service reads `.env`, publishes port 8000, and persists the audit database and uploaded files in named volumes. `docker compose down` preserves those volumes; `docker compose down -v` removes them and their data. The image runs Uvicorn as a non-root user and binds to `0.0.0.0` inside the container. The sample knowledge base is stored separately at `/app/sample_kb`, so the audit volume does not hide it. Index the sample documents with `docker compose exec app python ingest_sample_kb.py`. The service health check calls `/api/health`. `.dockerignore` excludes environment files, local databases, uploads, virtual environments, and unrelated demo assets from the build context.

## Configuration

Settings are loaded from `.env` by Pydantic Settings. The development entry point also loads `.env` before starting the server.

| Variable | Default | Required / purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | Empty | Required for routing, grading, answers, and embeddings. |
| `PINECONE_API_KEY` | Empty | Required for private-knowledge retrieval and document indexing. |
| `TAVILY_API_KEY` | Empty | Required only when the workflow needs public-web fallback. |
| `OPENAI_MODEL` | `gpt-4o-mini` | Chat model used by the workflow. |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Model used to embed documents and queries. The vector dimension must match the Pinecone index. |
| `PINECONE_INDEX_NAME` | `fde-hr-policy-rag` | Pinecone index name. |
| `PINECONE_NAMESPACE` | `company-hr-kb` | Namespace containing this knowledge base. |
| `TOP_K` | `4` | Number of chunks retrieved per private-KB search. |
| `MAX_RETRIES` | `1` | Maximum query rewrites after weak web evidence. |
| `ADMIN_API_KEY` | `change-me-in-production` | Shared secret required by the document-ingestion endpoint. **Set a strong, unique value before use.** |
| `APP_NAME` | `Enterprise HR Policy Agentic RAG Copilot` | Display/API application name. |
| `APP_ENV` | `development` | Application environment label. |
| `AUDIT_DB_PATH` | `data/audit.db` | SQLite audit database location. |
| `UPLOAD_DIR` | `uploads/` | Where uploaded source files are stored. |
| `SAMPLE_KB_DIR` | `data/sample_kb/` | Directory read by `ingest_sample_kb.py`. |

The Pinecone index is created automatically if it does not exist, using the configured embedding dimension and AWS `us-east-1` serverless settings. **Important:** the current implementation deletes and recreates the configured index if its dimension does not match the embedding model; this destroys vectors in that index. Use a dedicated demo index and verify its contents before changing embedding models.

## Indexing documents

### Index the sample knowledge base

After configuring OpenAI and Pinecone credentials:

```bash
python ingest_sample_kb.py
```

The script loads every file directly inside `SAMPLE_KB_DIR`, splits the content, embeds it, and writes it to the configured Pinecone namespace.

### Upload a document

The web UI's **Add HR Document** dialog uploads a file and sends the `ADMIN_API_KEY` value in the `X-Admin-Key` header. The API accepts `.pdf`, `.txt`, `.md`, and `.docx`.

The equivalent API request using `curl` is:

```bash
curl -X POST http://127.0.0.1:8000/api/ingest \
  -H "X-Admin-Key: replace-with-your-admin-key" \
  -F "file=@./path/to/approved-handbook.pdf"
```

On Windows, use `curl.exe` if PowerShell resolves `curl` to a PowerShell alias.

## API reference

### `GET /api/health`

Returns a simple health response:

```json
{"status": "ok", "service": "Enterprise HR Policy Agentic RAG Copilot"}
```

### `POST /api/chat`

Request:

```json
{"question": "What is the remote work policy?"}
```

The question must contain 2–3,000 characters. Successful responses include:

| Field | Description |
| --- | --- |
| `answer` | Generated answer or insufficient-evidence message |
| `source_used` | `direct`, `private_kb`, `web_search`, or `insufficient_evidence` |
| `trace` | Human-readable workflow steps |
| `citations` | Private document labels and/or public web citations |
| `rewritten_query` | Final query used after any rewrite, otherwise the original question |

### `POST /api/ingest`

Multipart upload with a `file` field and `X-Admin-Key` header. Successful responses include the saved filename, number of chunks, and created vector IDs. Unsupported extensions return HTTP 400; an incorrect admin key returns HTTP 401.

## Testing and development

There is no configured automated test suite in the repository yet. `test/test.py` is a small manual ingestion/chunking script, not a test-runner suite. For a basic development smoke check:

1. Install requirements and configure credentials.
2. Start the server and request `/api/health`.
3. Index the sample knowledge base.
4. Ask a question supported by the sample handbook and verify the source is private knowledge.
5. Ask a question not covered by the sample documents and verify fallback behavior when Tavily is configured.
6. Upload a small test document and verify that the ingestion endpoint reports its chunks.

The chat workflow calls paid external services; use short, non-sensitive test questions and monitor provider usage.

## FDE pilot guidance

For a real organization, treat this repository as a starting point for discovery and a controlled pilot—not as a production HR decision system.

1. **Discover:** identify employee intents, policy owners, regions, languages, escalation paths, and unacceptable failure modes with HR and IT.
2. **Prepare the knowledge base:** use approved, current documents; record owners/effective dates; remove obsolete copies; and agree on a refresh and deletion process.
3. **Validate:** build a representative, HR-reviewed question set. Measure answer correctness, citation support, abstention quality, fallback accuracy, latency, and cost. Set acceptance thresholds with stakeholders before pilot use.
4. **Pilot safely:** limit the audience, provide a clear route to a human HR contact, collect feedback, review audit records under an approved retention policy, and pause the system if unsupported or misleading answers occur.
5. **Operationalize:** assign service, document, security, and incident owners; define monitoring, access reviews, backups, retention, and change management.

No measured accuracy, time savings, or business impact is claimed by this demo. Establish a baseline and report results from an evaluated pilot before making impact claims.

## Security, privacy, and production limitations

- Questions and uploaded documents may be sent to OpenAI, Pinecone, and (on fallback) Tavily. Use only data approved for those services and check applicable contracts, retention settings, residency requirements, and organizational policy.
- The SQLite audit table stores successful chat questions in plaintext along with the source and trace. Protect the database, define access and retention controls, and avoid sending sensitive personal data in prompts.
- Uploaded files are saved under `UPLOAD_DIR`; current code has no upload size limit, malware scanning, or lifecycle cleanup.
- Ingestion uses one shared API key, whose default is insecure. There is no user identity, role-based authorization, or enterprise SSO. Do not expose the development server to the public internet.
- The development server binds to `127.0.0.1` and enables reload. Production hosting needs a hardened server configuration, TLS, authentication/authorization, rate limits, request and upload limits, secret management, monitoring, and reviewed data-handling controls.
- Retrieved chunks and web search results are model inputs, not verified policy. The assistant can still make mistakes; external information must not be represented as company policy without HR review.
- Indexing is not a full document-management system: there is no deduplication, source versioning, per-document deletion workflow, or automatic re-index on source edits.

## Troubleshooting

| Symptom | Checks |
| --- | --- |
| `OPENAI_API_KEY is missing` | Set the key in `.env` and restart the app. |
| `PINECONE_API_KEY is missing` | Set the key before indexing or asking a question that needs private-KB retrieval. |
| `TAVILY_API_KEY is missing` | Set it if questions may need web fallback; greetings and sufficient private-KB answers do not need Tavily. |
| Pinecone dimension error or index recreation | Confirm `EMBEDDING_MODEL` matches the index dimension. The current code deletes a mismatched configured index; use a disposable index during development. |
| LangSmith `JSONDecodeError` / HTTP 405 on `/runs/multipart` | The application code does not explicitly configure LangSmith, but LangChain tracing can be enabled through process environment settings. Verify that tracing is intentional, that the configured LangSmith endpoint is the correct service/region URL (and is not an incompatible proxy), and that the installed LangSmith client is current. The “run compression is not enabled” message is a performance/compatibility warning; the 405 is the rejected trace-ingestion request. Disable optional tracing if it is not needed. An OpenAI `200 OK` log only confirms that particular model request succeeded; it does not confirm the entire chat workflow completed. |

## License and data

This project is licensed under the Apache License 2.0. See [LICENSE](LICENSE) for the full text. Copyright 2026 Enterprise HR Employee Support Copilot contributors.

The license applies to this project's code and documentation; third-party dependencies and user-provided or organization-specific documents may have separate terms. Confirm you have the necessary rights before using or redistributing those materials.
