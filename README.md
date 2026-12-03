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

![JourneyGraph AI architecture — ingestion, hybrid GraphRAG, parallel specialist agents, evidence validation and bounded retry](docs/images/journeygraph-architecture.svg)

The four specialist branches synchronize before synthesis. Validation permits a bounded retry and abstains when evidence is insufficient.

Graph relation convention: `(dependent)-[:DEPENDS_ON]->(dependency)`; `USES`, `REQUIRES`, `RUNS_ON` and `TRIGGERED_BY` also represent dependency edges. `TARGETS` and `NEXT` are informational and excluded from failure propagation. The impact algorithm uses reverse BFS and returns one shortest discovered path per affected journey. General retrieval traverses both directions and includes cross-links. Retrieval is limited to 120 nodes and approximately 500 evidence edges; reported truncation indicates an incomplete neighborhood. A maximum of 5 hops and 4 seed entities controls search breadth.

## Customer journey knowledge graph

The following view is a subset of the actual synthetic graph in [examples/demo.json](examples/demo.json). The full sample includes 15 entities and 20 relationships across nine entity types.

```mermaid
flowchart LR
    CART["Abandoned cart recovery"] -->|TARGETS| VIP["High-value customers"]
    CART -->|TRIGGERED_BY| EVENT["Commerce cart abandoned"]
    CART -->|USES| EMAIL["Email channel"]
    CART -->|RUNS_ON| AJO["Adobe Journey Optimizer"]
    CART -->|USES| ACTION["Send personalized email"]
    EVENT -->|RUNS_ON| COM["Commerce platform"]
    EMAIL -->|DEPENDS_ON| SERVICE["Email delivery service"]
    ACTION -->|DEPENDS_ON| SERVICE
    WELCOME["Welcome onboarding"] -->|REQUIRES| CONSENT["Marketing consent"]
    WELCOME -->|USES| EMAIL
    WELCOME -->|TARGETS| VIP
    LOYAL["Loyalty retention"] -->|REQUIRES| CONSENT
    LOYAL -->|USES| PUSH["Mobile push"]
    LOYAL -->|TARGETS| VIP
    classDef journey fill:#e0e7ff,stroke:#6366f1,color:#312e81
    classDef entity fill:#ccfbf1,stroke:#0d9488,color:#134e4a
    classDef channel fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef policy fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef service fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
    class CART,WELCOME,LOYAL journey
    class VIP,EVENT,AJO,COM,ACTION entity
    class EMAIL,PUSH channel
    class CONSENT policy
    class SERVICE service
```

Cart recovery intentionally lacks an explicit consent dependency in the sample. The consent agent flags this as a metadata gap for review, not a proven violation.

## Example: cross-platform failure-impact simulation

**Question:** What happens if our email delivery service fails?

| Potentially affected journeys | No dependency found | Consent metadata reviews |
| :---: | :---: | :---: |
| **2** | **1** | **1** |

```mermaid
flowchart TD
    S["Email delivery service<br/>Hypothetical failure"]
    E["Email channel"] -->|DEPENDS_ON| S
    W["Welcome onboarding<br/>Potentially affected"] -->|USES| E
    C["Abandoned cart recovery<br/>Potentially affected"] -->|USES| E
    L["Loyalty retention<br/>No dependency found"] -->|USES| P["Mobile push"]
    C -.-> M["Missing explicit consent dependency<br/>Review metadata"]
    classDef affected fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
    classDef unaffected fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef warning fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef channel fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    class S,W,C affected
    class L,P unaffected
    class M warning
    class E channel
```

**Evidence path:** Abandoned cart recovery → `USES` → Email channel → `DEPENDS_ON` → Email delivery service.

This is read-only reverse dependency reachability over synthetic metadata, not a prediction of customer-level impact or a live service health check. The dashed consent-review annotation is an analytical finding, not a stored graph edge.

## Capability matrix

| Capability | Implementation |
| --- | --- |
| Journey GraphRAG | Hybrid seed retrieval and bounded multi-hop graph expansion |
| Dependency intelligence | Upstream and downstream evidence paths |
| Blast-radius analysis | Reverse dependency reachability |
| Audience overlap | Shared segment definitions |
| Consent intelligence | Missing consent metadata review |
| Journey optimization | Structural risk findings |
| What-if analysis | Read-only failure simulation |
| Explainable AI | Source references and validated evidence IDs |
| Agent orchestration | LangGraph fan-out/fan-in, bounded retry |
| Enterprise dashboard | Interactive graph explorer and REST API |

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

## Google Ads engineering — repository-specific visual design gallery

Journey dependency reasoning. The existing graph stores tenant-scoped journey, event, service, channel and consent metadata; it does not implement causal attribution. These ten diagrams describe independent conceptual proposals, not live Google integration, production deployment, measured results or affiliation.

### Adaptation strategy for the current repository

Reuse the tenant-scoped typed inventory, Neo4j/SQLite snapshot layer, bounded Python traversal, four specialist analyses and evidence validator. Add Google Ads resource metadata and GA4 aggregate event definitions with explicit mappings; no user-level attribution or live activation.

Google integration references: [Google Ads reporting](https://developers.google.com/google-ads/api/docs/reporting/uireports) · [GA4 Data API](https://developers.google.com/analytics/devguides/reporting/data/v1) · [Merchant API](https://developers.google.com/merchant/api/guides/products/overview). These are proposed adapter contracts; live data access and field compatibility must be validated separately.

### 01. Cross-channel dependency graph

![JourneyGraphAI: Cross-channel dependency graph](docs/graphics/google-ads/01-system-architecture.svg)

**Concept and architecture.** Model shared journey metadata and dependencies, not cross-device user identity.

**How to read it.** Nodes are domain entities and links are proposed associations or dependencies. Components: Journey; Search campaign; YouTube touchpoint; Conversion goal; Email service; Consent policy.

**Step-by-step workflow:** Import journey, campaign, channel, event and conversion goal definitions; connect through validated typed edges and source references. Resolve a natural-language query to a bounded seed set.

**How to adapt the current repository:** Extend inventory schema with Ads campaign/channel identifiers and GA4 event definitions, preserving the same storage-independent traversal logic.

**Outputs, failure handling and validation:** Reject incompatible endpoints and cross-tenant references; return metadata paths rather than individual customer journeys.

### 02. Reverse blast-radius traversal

![JourneyGraphAI: Reverse blast-radius traversal](docs/graphics/google-ads/02-knowledge-graph.svg)

**Concept and architecture.** Reverse reachability identifies affected definitions; actual conversion loss is not measured.

**How to read it.** Nodes are domain entities and links are proposed associations or dependencies. Components: Failed event service; Journey A; Journey B; Shared dataset; Conversion action; Affected channel.

**Step-by-step workflow:** Given a failed event service, find direct dependents, traverse reverse dependency edges, deduplicate impacted journey definitions and report path evidence.

**How to adapt the current repository:** Reuse existing reverse-reachability failure simulation; add advertiser-side event collector and conversion action dependencies from reviewed inventory.

**Outputs, failure handling and validation:** Test diamonds, cycles, depth truncation and unknown services; no numerical revenue or conversion loss is implied.

### 03. Journey specialist fan-out

![JourneyGraphAI: Journey specialist fan-out](docs/graphics/google-ads/03-agent-workflow.svg)

**Concept and architecture.** Specialists analyze independent evidence; the evaluator checks cited IDs and can retry once.

**How to read it.** Branches are separate inputs or analyses that must be reconciled downstream. Components: Pinned graph; Path analysis; Shared audience analysis; Consent analysis; Evidence validation.

**Step-by-step workflow:** Pin snapshot, dispatch path, audience and consent/dependency analyses in distinct state keys; wait for required specialist outputs, validate evidence IDs and retry once if necessary.

**How to adapt the current repository:** Reuse native LangGraph four-specialist fan-out/fan-in; extend only the typed metadata input and specialist labels as appropriate.

**Outputs, failure handling and validation:** Test late branch, missing evidence and retry exhaustion; abstain after repeated validation failure.

### 04. Touchpoint dependency sequence

![JourneyGraphAI: Touchpoint dependency sequence](docs/graphics/google-ads/04-data-pipeline.svg)

**Concept and architecture.** Ordered conceptual event dependencies; no claim of observed person-level paths.

**How to read it.** Read from left to right; preserve evidence and state across stages. Components: Ad click metadata; Landing event; Journey action; Conversion event; Aggregate report.

**Step-by-step workflow:** Trace proposed dependencies from ad touchpoint metadata to landing event, journey action and conversion goal, then aggregate reporting. Preserve event-time and report-time semantics.

**How to adapt the current repository:** Extend graph entity types with event definitions and account-scoped source IDs; map through explicit configuration rather than user matching.

**Outputs, failure handling and validation:** Check ordering assumptions and missing edges; diagram describes a possible path, not observed individual journeys.

### 05. Consent completeness matrix

![JourneyGraphAI: Consent completeness matrix](docs/graphics/google-ads/05-governance.svg)

**Concept and architecture.** Missing policy metadata is a finding, not automatically a compliance violation.

**How to read it.** Compare the individual criteria; cells are not numerical measurements. Components: Declared purpose; Policy reference; Channel permission; Dataset retention; Missing metadata; Review required.

**Step-by-step workflow:** For each journey inspect declared purpose, channel permission references, dataset retention and policy metadata; flag missing documentation for reviewer.

**How to adapt the current repository:** Reuse existing consent metadata findings; add Google-specific purpose fields only where authorized source provides them.

**Outputs, failure handling and validation:** Distinguish absent metadata from policy breach; test missing, contradictory and outdated policy records.

### 06. GA4 and Ads metadata mapping

![JourneyGraphAI: GA4 and Ads metadata mapping](docs/graphics/google-ads/06-evaluation.svg)

**Concept and architecture.** Map authorized metadata and event definitions; do not join individual identities across systems.

**How to read it.** The upper row contains sources; the lower row represents mapping and analysis. Components: Google Ads campaign IDs; GA4 aggregate events; Approved CRM metadata; Explicit key mapping; Typed journey edges; Read-only analysis.

**Step-by-step workflow:** Fetch supported Ads metadata and GA4 aggregate event reports; normalize account/property identifiers and campaign mapping, import only reviewed typed definitions.

**How to adapt the current repository:** Add read-only Google adapters alongside existing Adobe integration boundary; stage and validate before snapshot replacement.

**Outputs, failure handling and validation:** Test unsupported resource fields, missing mappings and differing reporting granularity; never join raw identities.

### 07. Path evidence reconstruction

![JourneyGraphAI: Path evidence reconstruction](docs/graphics/google-ads/07-use-case.svg)

**Concept and architecture.** Preserve typed paths and source references; the model cannot invent attribution.

**How to read it.** Read from left to right; preserve evidence and state across stages. Components: Question; Entity resolution; Bounded graph walk; Source references; Grounded answer.

**Step-by-step workflow:** Resolve query terms via lexical/optional semantic ranking, expand bounded neighborhoods, collect edge paths and source references, validate result-local citation IDs.

**How to adapt the current repository:** Reuse existing lexical/embedding retrieval and source path reconstruction; extend source metadata with report date and resource identifier.

**Outputs, failure handling and validation:** Evaluate path precision and citation validity; optional model narrative cannot invent attribution or missing dependencies.

### 08. Shared segment semantics

![JourneyGraphAI: Shared segment semantics](docs/graphics/google-ads/08-cloud-deployment.svg)

**Concept and architecture.** Shared definition IDs do not establish audience membership overlap.

**How to read it.** Branches are separate inputs or analyses that must be reconciled downstream. Components: Shared segment definition; Journey A reference; Journey B reference; No membership claim.

**Step-by-step workflow:** Find shared segment definition references used by two journeys and inspect their source IDs and version. Report shared definitions only, not actual overlap.

**How to adapt the current repository:** Reuse existing shared-audience specialist; add explicit distinction between audience resource reference and membership evidence.

**Outputs, failure handling and validation:** Test equivalent names with different IDs, changed definitions and missing membership data; suppress overlap claims.

### 09. Journey failure scenario

![JourneyGraphAI: Journey failure scenario](docs/graphics/google-ads/09-domain-controls.svg)

**Concept and architecture.** Proposed read-only failure simulation highlights impacted definitions and uncertainty.

**How to read it.** Nodes are domain entities and links are proposed associations or dependencies. Components: Broken landing event; Paid search journey; PMax journey; Event dependency; Conversion goal.

**Step-by-step workflow:** Introduce a synthetic broken landing event in the dependency inventory; run reverse traversal to identify paid-search and PMax journey definitions with shared dependency.

**How to adapt the current repository:** Reuse existing read-only simulation and interactive graph preview; map advertiser-controlled landing or tag service explicitly.

**Outputs, failure handling and validation:** Report affected definitions and unknown business impact; test alternative paths and unobserved dependencies.

### 10. Dependency validation plan

![JourneyGraphAI: Dependency validation plan](docs/graphics/google-ads/10-domain-validation.svg)

**Concept and architecture.** Evaluate graph traversal and provenance; no causal or attribution benchmark is claimed.

**How to read it.** Read from left to right; preserve evidence and state across stages. Components: Typed edge fixture; Reverse reachability; Missing consent; Tenant isolation; Evidence replay.

**Step-by-step workflow:** Construct typed fixtures with known forward/reverse paths, shared definitions, missing consent and unauthorized tenant edges; replay both storage modes where supported.

**How to adapt the current repository:** Extend current tests with mock Google metadata and report mapping cases; validate adapter contracts before connecting live sources.

**Outputs, failure handling and validation:** Measure path recall, evidence validity and isolation; no cross-channel causal attribution benchmark is claimed.

## Meta / Facebook engineering — repository-specific visual gallery

**Meta click-to-message and commerce journey dependency intelligence.** Reuse tenant inventory, typed graph storage, reverse traversal, specialist fan-in and citation validation. Map authorized ad, referral, conversation and conversion metadata; no user-level cross-platform attribution.

Independent proposed adaptations; no live Meta integration, official affiliation, internal architecture or measured outcomes claimed. Validate API version, app review, permissions and platform terms before implementing.

### 01. Click-to-message journey graph

![JourneyGraphAI: Click-to-message journey graph](docs/graphics/meta-facebook/01-click-to-message-journey-graph.svg)

**Concept and step-by-step workflow:** Map permitted referral metadata to a business conversation definition and possible commerce path. Preserve unknown referral and source scope.

**Diagram reading guide:** Ad set → Ad creative; Ad creative → Referral context; Referral context → Business conversation; Business conversation → Catalog inquiry; Business conversation → Conversion goal. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Extend typed inventory with Meta ad and channel reference entities; do not infer an identity from impressions.

**Expected outputs, failure handling and validation:** Metadata path is not deterministic attribution; reject cross-tenant links.

### 02. Channel touchpoint sequence

![JourneyGraphAI: Channel touchpoint sequence](docs/graphics/meta-facebook/02-channel-touchpoint-sequence.svg)

**Concept and step-by-step workflow:** Represent a possible business journey through declared touchpoint types and event definitions. Track report times separately from business event times.

**Diagram reading guide:** Facebook or Instagram ad → Message entry → Product question → Human or agent reply → Aggregate outcome. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Reuse journey/event/channel schema; add proposed WhatsApp/Messenger/Instagram labels and explicit mappings.

**Expected outputs, failure handling and validation:** Unknown event remains unknown; no actual person-level path is implied.

### 03. Reverse webhook dependency

![JourneyGraphAI: Reverse webhook dependency](docs/graphics/meta-facebook/03-reverse-webhook-dependency.svg)

**Concept and step-by-step workflow:** Traverse reverse dependencies from advertiser-side messaging component to affected journey definitions and reporting paths.

**Diagram reading guide:** Webhook endpoint → Message ingress; Message ingress → Lead journey; Message ingress → Commerce journey; Message ingress → Support journey; Lead journey → Reporting service. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Reuse reverse reachability simulation; import reviewed webhook and queue inventory as service edges.

**Expected outputs, failure handling and validation:** Deduplicate affected definitions; no numerical conversion loss estimate.

### 04. Journey specialist synchronization

![JourneyGraphAI: Journey specialist synchronization](docs/graphics/meta-facebook/04-journey-specialist-synchronization.svg)

**Concept and step-by-step workflow:** Run relevant documented specialists on one snapshot; join their outputs, validate citations and retry boundedly on failure.

**Diagram reading guide:** Pinned inventory → Path reasoning; Pinned inventory → Shared definition analysis; Pinned inventory → Policy completeness; Path reasoning → Evidence validator; Shared definition analysis → Evidence validator; Policy completeness → Evidence validator. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Reuse native fan-out/fan-in and bounded traversal; expand source-qualified channel vocabulary.

**Expected outputs, failure handling and validation:** Test missing branch and stale revision; abstain if required evidence fails.

### 05. Referral and outcome mapping

![JourneyGraphAI: Referral and outcome mapping](docs/graphics/meta-facebook/05-referral-and-outcome-mapping.svg)

**Concept and step-by-step workflow:** Validate referral IDs when provided, map to reviewed business campaign/event definitions, then stage typed edges with source provenance.

**Diagram reading guide:** Allowed referral metadata → Business event definition → Explicit mapping → Graph import → Aggregate review. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Add proposed read-only Meta metadata adapter and import contract alongside Adobe integration.

**Expected outputs, failure handling and validation:** Missing referral never becomes guessed attribution; incompatible IDs reject.

### 06. Channel permission completeness

![JourneyGraphAI: Channel permission completeness](docs/graphics/meta-facebook/06-channel-permission-completeness.svg)

**Concept and step-by-step workflow:** Inspect documented policy metadata for each journey definition and flag missing references before any future execution.

**Diagram reading guide:** Independent dimensions: Business ownership; Purpose metadata; Opt-in evidence; Retention scope; Template policy reference; Unknown fields. No measured values are implied.

**How to adapt the current repository:** Reuse consent completeness specialist; add messaging-policy metadata fields.

**Expected outputs, failure handling and validation:** Absence is a review finding, not definitive violation; no message is sent.

### 07. Shared catalog journey graph

![JourneyGraphAI: Shared catalog journey graph](docs/graphics/meta-facebook/07-shared-catalog-journey-graph.svg)

**Concept and step-by-step workflow:** Identify journeys referencing same catalog definition and product metadata; report shared dependencies without shared-person inference.

**Diagram reading guide:** Catalog definition → Instagram inquiry; Catalog definition → Messenger inquiry; Catalog definition → WhatsApp inquiry; Catalog definition → Product reference; Product reference → Evidence record. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Extend graph entity vocabulary with merchant catalog references; reuse shared-reference analysis.

**Expected outputs, failure handling and validation:** Test same-name catalog IDs and missing evidence; shared definition not overlap.

### 08. Journey validation plan

![JourneyGraphAI: Journey validation plan](docs/graphics/meta-facebook/08-journey-validation-plan.svg)

**Concept and step-by-step workflow:** Create synthetic message-entry and conversion-definition fixtures, compare known paths and denial cases.

**Diagram reading guide:** Independent dimensions: Referral mapping; Reverse reachability; Typed edge validation; Missing policy; Citation replay; Isolation. No measured values are implied.

**How to adapt the current repository:** Extend existing tests with mock Meta metadata; validate snapshot parity across storage modes.

**Expected outputs, failure handling and validation:** No measured attribution, live integration or campaign activation claim.

Official references: [Marketing API](https://developers.facebook.com/docs/marketing-api/) · [Graph API](https://developers.facebook.com/docs/graph-api/overview/) · [Meta developer docs](https://developers.facebook.com/docs/).

## Microsoft / Azure engineering — repository-specific visual gallery

**Dynamics 365 Customer Insights journey dependency reasoning.** Reuse tenant-scoped typed inventory, bounded forward/reverse traversal, specialist join and evidence validation. Map permitted Dataverse journey/segment/trigger metadata and UET conversion goal references without person-level attribution.

Independent proposed adaptations; no claim of live Microsoft integration, internal architecture, certification or measured results.

### 01. Trigger-based journey graph

![JourneyGraphAI: Trigger-based journey graph](docs/graphics/microsoft-azure/01-trigger-based-journey-graph.svg)

**Concept and step-by-step workflow:** Resolve journey and its trigger/segment metadata, traverse declared channel and conversion dependencies, attach source version and purpose. This is definition-level topology, not individual paths.

**Diagram reading guide:** Journey definition → Trigger metadata; Journey definition → Segment reference; Trigger metadata → Channel step; Segment reference → Channel step; Channel step → Conversion goal. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Extend typed inventory with Customer Insights journey/trigger identifiers and permitted Microsoft Advertising UET goal associations through reviewed mapping.

**Expected outputs, failure handling and validation:** Reject incompatible source IDs and cross-unit edges; no inferred causal attribution.

### 02. Reverse dependency investigation

![JourneyGraphAI: Reverse dependency investigation](docs/graphics/microsoft-azure/02-reverse-dependency-investigation.svg)

**Concept and step-by-step workflow:** Given a missing trigger or degraded source, reverse-traverse explicit dependency edges, deduplicate journeys and record supporting paths. Compare telemetry only if available.

**Diagram reading guide:** Dataverse event source → Trigger definition; Trigger definition → Journey A; Trigger definition → Journey B; Journey A → Affected definitions; Journey B → Affected definitions. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Reuse existing reverse-reachability simulation; add Dataverse event-source and integration inventory metadata rather than infer dependency from entity ownership.

**Expected outputs, failure handling and validation:** Unknown edges stay unknown; no predicted revenue or observed outage claim.

### 03. Journey and consent specialist join

![JourneyGraphAI: Journey and consent specialist join](docs/graphics/microsoft-azure/03-journey-and-consent-specialist-join.svg)

**Concept and step-by-step workflow:** Run required specialists on same snapshot, join result-local citations, validate evidence and flag missing purpose or dependency records. Shared definitions are not actual audience overlap.

**Diagram reading guide:** Pinned inventory → Path specialist; Pinned inventory → Shared segment specialist; Pinned inventory → Consent specialist; Path specialist → Evidence validator; Shared segment specialist → Evidence validator; Consent specialist → Evidence validator. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Reuse native LangGraph fan-in and bounded retry; extend source resource types and consent metadata vocabulary.

**Expected outputs, failure handling and validation:** Test late branch and stale source; insufficient evidence yields qualified answer or abstention.

### 04. Dataverse business-unit mapping

![JourneyGraphAI: Dataverse business-unit mapping](docs/graphics/microsoft-azure/04-dataverse-business-unit-mapping.svg)

**Concept and step-by-step workflow:** Resolve approved environment/business-unit scope, fetch supported definitions, normalize IDs and validate source mapping before graph import.

**Diagram reading guide:** Environment and unit → Authorized metadata; Authorized metadata → Normalize resource IDs; Normalize resource IDs → Validate typed edges; Validate typed edges → Atomic snapshot. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Add separate read-only Dataverse/Customer Insights adapter alongside Adobe integration, preserve storage-independent traversal.

**Expected outputs, failure handling and validation:** Reject inaccessible resource and invalid mappings; no cross-unit user joins.

### 05. Journey policy completeness graph

![JourneyGraphAI: Journey policy completeness graph](docs/graphics/microsoft-azure/05-journey-policy-completeness-graph.svg)

**Concept and step-by-step workflow:** Inspect declared metadata for each path; record missing purpose or policy references without asserting definitive platform noncompliance.

**Diagram reading guide:** Journey → Purpose reference; Journey → Channel permission; Journey → Retention reference; Purpose reference → Review findings; Channel permission → Review findings; Retention reference → Review findings. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Reuse consent completeness analysis; introduce source-versioned Customer Insights compliance references where permitted.

**Expected outputs, failure handling and validation:** Missing metadata is review finding; no actual messages sent or journeys published.

### 06. Journey graph validation

![JourneyGraphAI: Journey graph validation](docs/graphics/microsoft-azure/06-journey-graph-validation.svg)

**Concept and step-by-step workflow:** Create synthetic definition and dependency fixtures with known path counts and denied scope; verify retrieval and evidence replay across supported storage modes.

**Diagram reading guide:** Typed fixture → Reverse paths; Typed fixture → Shared definitions; Typed fixture → Business-unit isolation; Reverse paths → Cited result; Shared definitions → Cited result; Business-unit isolation → Cited result. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Extend tests with mocked Dataverse definitions and UET goal metadata; validate adapters separately.

**Expected outputs, failure handling and validation:** No measured attribution or actual Dynamics integration claimed.

References: [Microsoft Advertising report types](https://learn.microsoft.com/en-us/advertising/guides/report-types) · [Customer Insights](https://learn.microsoft.com/en-us/dynamics365/customer-insights/) · [Microsoft Graph](https://learn.microsoft.com/en-us/graph/overview).

## Netflix engineering — repository-specific visual gallery

**Streaming discovery and playback dependency reasoning.** Reuse tenant-scoped typed inventory, bounded traversal, reverse reachability, specialist fan-in and evidence validator. Model journey definitions, not private viewing histories.

Independent proposed adaptations inspired by public engineering writing; no private Netflix access, deployed integration, certification or measured results. Examples use fictional or appropriately licensed data.

### 01. Discovery-to-play definition graph

![JourneyGraphAI: Discovery-to-play definition graph](docs/graphics/netflix/01-discovery-to-play-definition-graph.svg)

**Concept and step-by-step architecture:** Represent declared touchpoint and event semantics, link explicit dependencies and preserve source revisions. A path describes a possible experience, not a particular member's journey.

**Diagram reading guide:** Homepage row definition → Title detail definition; Title detail definition → Play request definition; Play request definition → Session start; Session start → QoE outcome definition. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Extend typed inventory with fictional content, UI canvas and playback event definitions; use explicit mappings and keep source types separate.

**Expected outputs, failure handling and validation:** Reject unsupported links and cross-tenant IDs; no deterministic member attribution.

### 02. Shared discovery surface dependencies

![JourneyGraphAI: Shared discovery surface dependencies](docs/graphics/netflix/02-shared-discovery-surface-dependencies.svg)

**Concept and step-by-step architecture:** Find touchpoints sharing a title catalog definition, deduplicate affected definitions after catalog change, cite paths from pinned revision.

**Diagram reading guide:** Shared catalog definition → Homepage row; Shared catalog definition → Search results; Shared catalog definition → Title detail; Homepage row → Affected definitions; Search results → Affected definitions; Title detail → Affected definitions. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Reuse shared-reference specialist and graph traversal; add title version and display canvas nodes.

**Expected outputs, failure handling and validation:** Shared definition is not audience intersection; test duplicate and missing references.

### 03. Reverse playback event dependency

![JourneyGraphAI: Reverse playback event dependency](docs/graphics/netflix/03-reverse-playback-event-dependency.svg)

**Concept and step-by-step architecture:** Given a hypothetical degraded event source, reverse-traverse explicit reporting dependencies and identify affected metric definitions. Distinguish instrumentation failure from experience failure.

**Diagram reading guide:** Playback event source → Startup metric definition; Startup metric definition → Quality report; Startup metric definition → Experiment metric; Quality report → Affected definitions; Experiment metric → Affected definitions. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Reuse reverse reachability; import reviewed event-source and metric inventory from synthetic data only.

**Expected outputs, failure handling and validation:** No observed outage or estimated revenue loss; missing edges remain unknown.

### 04. Journey specialist synchronization

![JourneyGraphAI: Journey specialist synchronization](docs/graphics/netflix/04-journey-specialist-synchronization.svg)

**Concept and step-by-step architecture:** Run required specialists on same snapshot, join typed results and validate citations before synthesis; report absent policy metadata as review finding.

**Diagram reading guide:** Pinned journey inventory → Path analysis; Pinned journey inventory → Shared definition analysis; Pinned journey inventory → Consent completeness; Path analysis → Evidence evaluator; Shared definition analysis → Evidence evaluator; Consent completeness → Evidence evaluator. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Reuse four-specialist native workflow and bounded retry; map fictional streaming event/channel vocabulary into typed contracts.

**Expected outputs, failure handling and validation:** Slow or missing required branch yields partial or inconclusive response.

### 05. Metric taxonomy mapping

![JourneyGraphAI: Metric taxonomy mapping](docs/graphics/netflix/05-metric-taxonomy-mapping.svg)

**Concept and step-by-step architecture:** Map events only by reviewed stable IDs, unit and semantics; preserve distinct discovery, playback and measurement definitions.

**Diagram reading guide:** Discovery event schema → Explicit mapping; Playback event schema → Explicit mapping; Explicit mapping → Versioned definitions; Versioned definitions → Graph import. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Extend import validator with event version, metric denominator and source namespace; no private Netflix API required.

**Expected outputs, failure handling and validation:** Reject incompatible grain and same-name different semantics.

### 06. Discovery journey evaluation

![JourneyGraphAI: Discovery journey evaluation](docs/graphics/netflix/06-discovery-journey-evaluation.svg)

**Concept and step-by-step architecture:** Test synthetic graph with known reachable sets and missing metadata; verify path IDs, tenant isolation and evaluator abstention independently.

**Diagram reading guide:** Fictional definitions → Known forward paths; Fictional definitions → Known reverse paths; Fictional definitions → Scope and policy test; Known forward paths → Cited result; Known reverse paths → Cited result; Scope and policy test → Cited result. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Extend existing test suite across native/local graph modes; add illustrative title and playback dependencies.

**Expected outputs, failure handling and validation:** No Netflix usage data or measured attribution.

Public inspiration: [Netflix Technology Blog](https://netflixtechblog.com/genpage-towards-end-to-end-generative-homepage-construction-at-netflix-77146fba8a08). The diagrams are independent application proposals, not a reproduction of Netflix's architecture.
