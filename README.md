# Enterprise Document Intelligence System

EDIS turns large collections of enterprise documents into searchable, traceable knowledge. Ask questions in plain language and get answers grounded in your documents, with the source file and page for every claim. It can also summarize long reports and compare two documents or versions.

The project uses real public documents from the BFSI domain (banking, financial services and insurance): RBI regulatory directions, IRDAI circulars, and annual reports from HDFC Life and LIC.

## Key Features

### Document Chat

Ask questions across a knowledge base and get answers with citations.

- **Hybrid retrieval:** dense vector search (ChromaDB) and keyword search (SQLite FTS5), merged with reciprocal rank fusion.
- **Reranking:** a cross-encoder rescores the candidates (local model, Cohere, or off) and a minimum score filters out weak matches.
- **Query rewriting:** follow-up questions are rewritten into standalone search queries. If the rewrite finds too little, the original question is tried.
- **Grounded answers:** the model may only answer from the retrieved excerpts and must return the IDs of the excerpts it used. If the evidence is missing, EDIS says so instead of guessing.
- **Streaming** responses and saved conversation history.

### Analysis and Summary

Generate a structured summary and metadata for a document. Long documents are split into sections that are summarized in parallel and then combined (a map-reduce LangGraph workflow).

### Document Comparison

Compare two documents, such as two years of an annual report.

- **PDFs:** pages are aligned and compared page by page.
- **Other files:** both documents are summarized by topic, and the summaries are compared.

### Reports and Review

Analysis and comparison results are saved as reports. A reviewer can approve them or request changes, and reports can be exported as DOCX or PDF.

### Security and Limits

- Local accounts (SQLite) or JWT authentication. Production mode requires JWT.
- Per-user knowledge bases with ownership checks on every request.
- Upload validation: file type, size, page and character limits, and protection against path traversal and zip bombs.
- Request quotas per minute and per day, plus login-attempt limits.
- Structured JSON logs that leave out document content and private IDs.

## Architecture

```mermaid
flowchart LR
    UI[Web UI] --> API[FastAPI routes]
    API --> Portal[PortalService]
    Portal --> Ingest[Ingestion: parse, chunk, embed]
    Portal --> Chat[Document chat graph]
    Portal --> Analysis[Analysis graph]
    Portal --> Compare[Comparison graph]
    Ingest --> Chroma[(ChromaDB vectors)]
    Ingest --> FTS[(SQLite FTS5 keywords)]
    Chat --> Retrieval[Hybrid retrieval and reranking]
    Retrieval --> Chroma
    Retrieval --> FTS
    Chat --> LLM[Chat model]
    Analysis --> LLM
    Compare --> LLM
```

How a question is answered:

1. Rewrite the question into a standalone search query.
2. Search the vector index and the keyword index, then merge the results.
3. Rerank the candidates and keep the best excerpts, each tagged with its document and page.
4. Ask the model to answer only from those excerpts and to cite them.
5. Check the answer's citations and return it with its sources.

## Tech Stack

| Area | Tools |
|---|---|
| API and server | FastAPI, Uvicorn |
| LLM orchestration | LangChain Core, LangGraph |
| Chat models | OpenAI-compatible API, Groq, Google Gemini |
| Embeddings | Hugging Face (hosted or local via fastembed), Google |
| Vector and keyword search | ChromaDB, SQLite FTS5 |
| Reranking | fastembed cross-encoder, Cohere (optional) |
| Document parsing | PyMuPDF, docx2txt |
| Report export | python-docx, ReportLab |
| Observability | structlog JSON logs, LangSmith tracing (optional) |
| Front end | HTML, CSS and JavaScript |

## Project Structure

| Path | Contents |
|---|---|
| `app/main.py` | FastAPI app: middleware, error handling and page routes |
| `app/api/` | REST endpoints for documents, chat, analysis, comparison, reports and accounts |
| `app/ai_module/` | Ingestion, retrieval, reranking, prompts, schemas and the LangGraph workflows |
| `app/services/` | Orchestration, storage, background jobs, request limits, reviews and export |
| `app/utils/` | Logging, exceptions, model provider and provider error handling |
| `app/config/config.py` | All settings, read from environment variables and validated at startup |
| `app/ui/` | Web interface |
| `data_downloading_scripts/` | Downloads the public dataset, from the command line or a Streamlit app |
| `tests/` | pytest suite |

## Getting Started

### Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- An API key for at least one chat provider, plus a Hugging Face token for embeddings

### Installation

```bash
uv sync
```

### Configuration

Copy `env.example` to `.env` and fill in your keys. The main settings are:

| Variable | Purpose |
|---|---|
| `LLM_PROVIDER` | Chat model provider: `openai`, `groq` or `google` |
| `CHAT_LLM_PROVIDER` | Optional override for chat only |
| `OPENAI_API_KEY`, `GROQ_API_KEY`, `GOOGLE_API_KEY` | Key for the selected provider |
| `EMBEDDING_PROVIDER` | `huggingface` or `google` |
| `HF_TOKEN` | Hugging Face token for hosted embeddings |
| `RETRIEVAL_RERANKER` | `local`, `cohere` or `none` |
| `LANGSMITH_TRACING` | Set to `true` to send traces to LangSmith |

The OpenAI provider works with any OpenAI-compatible endpoint. Its base URL is set by `openai_base_url` in `app/config/config.py`.

### Dataset

Put PDF, DOCX or TXT files in the `documents/` folder, or download the public BFSI dataset:

```bash
uv run python data_downloading_scripts/document_download.py
```

Or use the Streamlit downloader to choose how many files to fetch from each publisher:

```bash
cd data_downloading_scripts
uv run streamlit run streamlit_app.py
```

### Run the App

From the project root:

```bash
uv run uvicorn app.main:app --host 127.0.0.1 --port 8080 --reload
```

Then open <http://localhost:8080>.

| Page | Address |
|---|---|
| Home | `/` |
| Workspace | `/workspace` |
| Documentation (this README) | `/docs` |
| API Reference | `/api-reference` |

## API Reference

The full interactive reference is available at `/api-reference` while the app is running. The main endpoints are:

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/sessions/from-uploads` | Create a knowledge base from uploaded files |
| `POST` | `/api/dataset/knowledge-bases` | Create a knowledge base from the server dataset |
| `GET` | `/api/jobs/{job_id}` | Check the status of a background job |
| `POST` | `/api/sessions/{session_id}/chat/stream` | Ask a question and stream the cited answer |
| `POST` | `/api/analyze` | Summarize and analyze a document |
| `POST` | `/api/compare` | Compare two documents |
| `GET` | `/api/reports` | List saved reports |
| `GET` | `/api/health` | Health check |

## Testing

```bash
uv sync --group dev
uv run python -m pytest -q tests
```

## Docker

```bash
docker build -t edis .
docker run -p 8080:8080 --env-file .env \
  -v edis-data:/app/output \
  -v "$(pwd)/documents:/app/documents:ro" \
  edis
```

- The dataset is not part of the image. Mount your `documents/` folder at `/app/documents` (read-only with `:ro`). Without it, uploads, chat, analysis and comparison still work, but loading the server dataset is unavailable.
- `/app/output` holds accounts, knowledge bases and history. Keep it on a volume so the data survives container restarts.
- Pass keys at runtime with `--env-file`. They are never copied into the image.

## License

Licensed under the Apache License 2.0. See `LICENSE`.
