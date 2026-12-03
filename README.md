# JourneyGraph AI

**Cross-platform customer journey dependency intelligence using GraphRAG.** Independent, unofficial integration prototype for Adobe Experience Platform (AEP), Journey Optimizer (AJO), CDP, CRM and commerce metadata. Not an Adobe product.

## What it does

- Imports a validated, tenant-scoped inventory of journeys, audiences, events, channels, services, actions, datasets, platforms and consent policies.
- Resolves question terms to seed entities using lexical matching and optional OpenAI embeddings; expands bounded multi-hop graph neighborhoods, retaining source references and paths.
- Runs four specialist analyses in a native LangGraph fan-out/fan-in workflow, then validates evidence IDs and retries once before abstaining. A deterministic local workflow is also provided.
- Computes reverse dependency reachability for read-only failure simulations. Shared audience findings describe shared segment definitions, not actual membership intersection. Consent findings flag missing metadata, not violations.
- Presents an interactive SVG graph, entity picker, query interface and JSON evidence in a standalone browser dashboard.
- Uses Neo4j for persistent graph storage in Docker Compose; SQLite supports local development. Both use the same bounded Python traversal engine over a tenant snapshot. No arbitrary user- or LLM-generated Cypher.

## Quickstart (Docker)

Prerequisites: Docker Engine and Compose v2. Copy `.env.example` to `.env` and replace the example password and API keys with independently generated secrets (`python -c 'import secrets; print(secrets.token_urlsafe(32))'`). Preserve the JSON structure of `JOURNEYGRAPH_KEYS`.

```bash
cp .env.example .env
# Edit .env before starting.
docker compose up --build -d
curl http://localhost:8000/health
```

Open http://localhost:8000, enter the configured admin key, choose `examples/demo.json`, click **Replace graph (admin)**. Select Email delivery service and click **Simulate failure**. Then ask a natural-language question. The sample contains 15 entities and 20 relationships; it is synthetic.

API example (replace placeholder with your configured admin key):

```bash
export JG_KEY='your-configured-admin-key'
curl -X PUT http://localhost:8000/v1/graph -H "X-API-Key: $JG_KEY" -H 'Content-Type: application/json' --data-binary @examples/demo.json
curl -X POST http://localhost:8000/v1/ask -H "X-API-Key: $JG_KEY" -H 'Content-Type: application/json' -d '{"question":"What happens if email delivery fails?","entity_id":"email-service","depth":3}'
curl -X POST http://localhost:8000/v1/impact -H "X-API-Key: $JG_KEY" -H 'Content-Type: application/json' -d '{"entity_id":"email-service","depth":5}'
```

Interactive API documentation: http://localhost:8000/docs.

## Local development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
pytest -q
export JOURNEYGRAPH_KEYS='{"local-demo-key-replace-me":{"tenant":"demo","role":"admin"}}'
uvicorn journeygraph.api:app --reload
```

Without `NEO4J_URI`, SQLite is selected. The native LangGraph execution engine is the default. Set `USE_LANGGRAPH=false` to explicitly choose the serial implementation. No OpenAI credentials are required. To use external semantic retrieval and LLM ranking, set `ENABLE_EXTERNAL_AI=true` and `OPENAI_API_KEY` after reviewing data egress policies. Optional `EMBED_MODEL` and `LLM_MODEL` override model names (defaults `text-embedding-3-small` and `gpt-4.1-mini`). The model ranks existing evidence-backed findings; it is deliberately not permitted to invent free-form claims. Model ranking errors fall back to extractive answers; embedding errors return HTTP 503.

Offline CLI (no server or graph database required):

```bash
python -m journeygraph.cli ask examples/demo.json 'What depends on email?' --entity email-service --local
python -m journeygraph.cli normalize examples/adobe_manifest.json /tmp/normalized.json
```

## Architecture

```mermaid
flowchart TD
    A[AEP / AJO / CRM / Commerce exports] --> B[Normalized metadata manifest]
    B --> C[Graph store: Neo4j or SQLite]
    Q[Question] --> R[Supervisor and hybrid retrieval]
    C --> R
    R --> D[Dependency agent]
    R --> I[Impact agent]
    R --> P[Consent agent]
    R --> O[Optimization agent]
    D --> S[Synthesizer]
    I --> S
    P --> S
    O --> S
    S --> V{Evidence validator}
    V -->|Valid| X[Grounded answer]
    V -->|Retry once| R
    V -->|Still insufficient| N[Abstain]
```

Graph relation convention: `(dependent)-[:DEPENDS_ON]->(dependency)`; `USES`, `REQUIRES`, `RUNS_ON` and `TRIGGERED_BY` also represent dependency edges. `TARGETS` and `NEXT` are informational and excluded from failure propagation. The impact algorithm uses reverse BFS and returns one shortest discovered path per affected journey. General retrieval traverses both directions and includes cross-links. Retrieval is limited to 120 nodes and approximately 500 evidence edges; reported truncation indicates an incomplete neighborhood. A maximum of 5 hops and 4 seed entities controls search breadth.

## API contracts

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Process liveness |
| GET | / | Web dashboard |
| PUT | /v1/graph | Atomic tenant graph replacement; admin only |
| GET | /v1/graph | Read tenant graph |
| POST | /v1/ask | GraphRAG analysis, findings and evidence |
| POST | /v1/impact | Read-only failure reachability |

Tenant and role are bound to API keys, never accepted from request bodies. The sample graph deliberately omits an explicit consent dependency on cart recovery, which is flagged for review. Email delivery failure reaches onboarding and abandoned cart recovery, but not loyalty retention.

## Repository layout

```
journeygraph/
  api.py           FastAPI endpoints, tenant auth and payload limits
  models.py        Strict Pydantic entity/edge schemas
  store.py         Neo4j and SQLite persistence
  retrieval.py     Hybrid seed retrieval, BFS and impact simulation
  agents.py        Native LangGraph workflow, four specialists, evaluator
  llm.py           Optional external embedding and ranking providers
  adobe.py         Explicit normalized export adapter
  cli.py           Offline CLI and normalization
  dashboard.html   Interactive browser workspace
examples/          Synthetic graph and normalized Adobe-style manifest
 tests/            Unit and API tests
 docs/             Adobe integration and production hardening notes
```

## Scope and production readiness

This is a production-oriented reference implementation, not a certified enterprise deployment. A real Adobe tenant is not included; the adapter expects an explicitly mapped manifest, not arbitrary raw AJO exports. No live journey mutations, customer PII ingestion, conversion prediction, live event ingestion, native graph-database vector index, or durable agent checkpoints are implemented. The native LangGraph and Neo4j integrations require dependency installation and integration verification. The checked local test suite uses SQLite and the explicit serial workflow; CI installs full dependencies and exercises the native workflow. For large graphs, replace snapshot traversal with indexed, tenant-scoped query-time graph retrieval and persistent embeddings; avoid embedding entire inventories per query. See `docs/PRODUCTION.md` for launch gates.
