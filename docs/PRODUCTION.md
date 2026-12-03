# Production hardening and release gates

Implemented: strict schemas, graph integrity checks, tenant-scoped storage, key-based reader/admin authorization, payload cap, non-root container, read-only reasoning, deterministic Cypher, bounded graph traversal, evidence reference validation, model-output allowlisting and opt-in external AI.

Before a public or enterprise deployment:

- Replace static environment keys with gateway-enforced OIDC/service identity, secrets manager, rotation and scoped authorization. Add TLS, rate limits, quotas, network policies, CORS policy if needed, and a CSP with externalized scripts. Keep Neo4j on an internal network; use database-scoped privileges and encryption.
- Implement per-sandbox mapping tests, versioned ingestion, source deletion reconciliation, PII detection, retention and data governance. Require user authorization for external AI data egress; model providers receive graph metadata if enabled.
- Add read/write concurrency integration tests, Neo4j backups and recovery drills, liveness/readiness separation, tracing, metrics, request IDs, durable audit events, and cost budgets. No SLA or load-test claim is made.
- Use graph database indexed, bounded query-time retrieval plus persistent vector embeddings for larger inventories. The current whole-tenant snapshot implementation is intentionally bounded to 5000 nodes and 20000 edges per graph. Embedding caching is process-local, not a persistent index; use tenant-scoped cache policies where required.
- Measure retrieval recall, precision of impact paths, abstention rates, evidence correctness and actual business relevance on labeled datasets. Evidence validation currently validates references, not semantic entailment by a model; deterministic specialists construct findings from graph data.
- Validate consent mapping with privacy and legal owners. Structural reachability is not actual outage impact, and shared audience definitions are not actual profile overlap. No live actions are taken.
- Pin audited dependency lockfiles and container digests, scan dependencies, run native LangGraph and Neo4j integration tests, browser accessibility checks, and load tests in the actual deployment environment.
