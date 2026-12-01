# KnowledgeVault

A multi-user hybrid Retrieval-Augmented Generation (RAG) backend for document ingestion and grounded question answering, built with FastAPI, Qdrant Cloud, Google Gemini, Groq, Celery, and Upstash Redis.

## Features

- User registration and authentication
- JWT-based authentication with OAuth2 bearer tokens
- Password hashing and secure credential verification
- User-scoped document access and vector isolation
- Document ingestion support (TXT, PDF)
- CRUD document management
- Asynchronous document ingestion using Celery and Upstash Redis
- Two-stage document extraction with structure-preserving Markdown parsing (`pymupdf4llm`) and EasyOCR fallback
- Two-stage header-aware chunking (`MarkdownHeaderTextSplitter` + `RecursiveCharacterTextSplitter`) with `[H1 > H2]` breadcrumb propagation
- 3072-dimensional Google Gemini dense embeddings
- BM25 sparse embeddings using FastEmbed
- Hybrid dense + sparse retrieval with Reciprocal Rank Fusion (RRF)
- User-scoped vector similarity search
- FlashRank cross-encoder reranking with a `0.01` relevance score floor
- Grounded answer generation with fail-fast multi-model Gemini fallback and cross-provider Groq failover
- Real-time response streaming

## Tech Stack

- Python 3.13
- FastAPI
- SQLAlchemy & SQLite
- Qdrant Cloud
- Google Gemini API
- Groq API
- LangChain Text Splitters
- FastEmbed
- FlashRank
- Celery & Upstash Redis
- JWT / OAuth2
- `pymupdf4llm` & EasyOCR

## Architecture Flows

### Document Ingestion
`Document Upload` → `Authenticate User` → `Create Document Metadata` → `Queue Celery Task` → `Extract Text (pymupdf4llm / EasyOCR Fallback)` → `Header-Aware Chunking` → `Generate Dense + Sparse Embeddings` → `Store Chunks in Qdrant with User ID`

### Query
`Authenticated User` → `Generate Dense Query Embedding` → `Generate Sparse BM25 Query Embedding` → `Filter by User ID` → `Dense + Sparse Retrieval` → `Reciprocal Rank Fusion (RRF)` → `FlashRank Reranking & Score Floor (≥ 0.01)` → `Grounded Generation (Gemini → Groq Failover)` → `Stream Response`

### Authentication
`Login` → `Verify Credentials` → `Generate JWT` → `Client Stores Access Token` → `Attach Bearer Token to Protected Requests` → `FastAPI Validates Token` → `Resolve Authenticated User`

## Retrieval Pipeline

KnowledgeVault uses a hybrid retrieval pipeline combining semantic and lexical search:

1. The user's query is embedded using Google's Gemini embedding model to produce a 3072-dimensional dense vector.
2. The same query is converted into a sparse BM25 representation using FastEmbed.
3. Dense and sparse searches independently retrieve candidate chunks scoped to the authenticated user in Qdrant.
4. Results are fused using Reciprocal Rank Fusion (RRF).
5. The fused candidates are reranked using FlashRank's cross-encoder (`ms-marco-MiniLM-L-12-v2`).
6. Chunks scoring below the `0.01` relevance floor are dropped before generation to eliminate out-of-context noise.

## Asynchronous Ingestion

Document processing is handled asynchronously using Celery and Upstash Redis so heavy extraction and embedding workloads never block the API request cycle:

1. The API authenticates the user and creates the document metadata record.
2. A Celery task is queued through Upstash Redis.
3. The worker extracts structured Markdown via `pymupdf4llm` (falling back to EasyOCR for scanned pages), splits text by heading boundaries with breadcrumb prefixes (`[H1 > H2]`) so sub-chunks retain parent context, and generates dense + sparse embeddings.
4. Processed chunks are upserted into Qdrant with the user's ID.

## Grounded Generation & Resilience

Generated answers are strictly grounded in the retrieved document context. If no chunks clear the relevance floor or the context does not contain the answer, the system explicitly states that the information is not available.

Responses are streamed incrementally via FastAPI's `StreamingResponse`. To handle provider outages and free-tier throttling without stalling requests:

- **Fail-fast timeouts:** Gemini requests use a `10s` HTTP timeout with SDK retries disabled (`attempts=1`) so fallback logic stays deterministic.
- **Multi-provider fallback chain:** Requests try `gemini-4-hydrogen` → `gemini-3.5-flash-lite` → Groq (`openai/gpt-oss-120b`) on API errors (`5xx`, `429`) or timeouts.
- **Mid-stream guard:** Failover only triggers before the first token is yielded, preventing stitched or corrupted output if a stream drops mid-sentence.

## Getting Started

### Prerequisites

- Python 3.13
- Qdrant Cloud account
- Google Gemini API key
- Groq API key
- Upstash Redis database

### Installation

```bash
git clone [https://github.com/HarshaVardhan-AS/KnowledgeVault.git](https://github.com/HarshaVardhan-AS/KnowledgeVault.git)
cd KnowledgeVault
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### Environment Variables

Create a `.env` file in the project root:

```env
GOOGLE_API_KEY=your_google_api_key
GROQ_API_KEY=your_groq_api_key
QDRANT_URL=your_qdrant_url
QDRANT_API_KEY=your_qdrant_api_key
DATABASE_URL=your_database_url
UPSTASH_REDIS_REST_URL=your_upstash_redis_url
UPSTASH_REDIS_REST_TOKEN=your_upstash_redis_token
```

### Run the API

```bash
uvicorn main:app --reload
```

### Run the Celery Worker

In a separate terminal:

```bash
celery -A worker.celery worker --loglevel=info -P solo
```

The API will be available at `http://127.0.0.1:8000` and interactive Swagger docs at `http://127.0.0.1:8000/docs`.

## Future Improvements

- Docker containerization
- DOCX support
- Multimodal document and image ingestion
- Automated CI/CD testing
- Improved metadata filtering
- Production deployment