# Adobe integration guide

This project consumes metadata only, via an explicit normalized manifest. It does not assume a universal raw export format or call private Adobe endpoints.

1. Create an Adobe Developer Console project with authorized AEP/AJO API access and service-to-service OAuth credentials as documented for the relevant API. Restrict access to approved sandboxes and resources.
2. Export the journey definitions and configuration metadata through the supported sandbox/package/export tooling available to your organization. Obtain journey step analytics through AEP approved dataset exports or Query Service when required. The current adapter does not ingest raw step events.
3. Map approved metadata to the schema in `examples/adobe_manifest.json`. Namespace IDs by platform and sandbox to prevent accidental collision. Include real provenance references such as dataset ID, journey version or source object ID. Do not include customer identifiers, email addresses or secrets.
4. Model journey→event as TRIGGERED_BY, journey→audience as TARGETS, journey→channel/action as USES, journey→consent policy as REQUIRES, and action→service as DEPENDS_ON. Only create relations supported by exported metadata or explicit operator mapping.
5. Run `python -m journeygraph.cli normalize manifest.json graph.json`. Review mapping coverage, then upload the normalized graph using PUT /v1/graph with a sandbox-scoped admin key. Upload replaces the complete tenant graph. Use a staging tenant for testing.
6. Compare impact results with known service dependencies. Review missing consent metadata and shared audience definitions manually; neither result proves actual compliance or overlap of profile memberships.

## Official references

- https://developer.adobe.com/journey-optimizer-apis/
- https://experienceleague.adobe.com/en/docs/journey-optimizer/using/connect-systems/apis/ajo-apis
- https://experienceleague.adobe.com/en/docs/journey-optimizer/using/configure-journeys/about-data-sources-events-actions
- https://experienceleague.adobe.com/en/docs/journey-optimizer/using/orchestrate-journeys/manage-journey/journey-step-events-overview
- https://experienceleague.adobe.com/en/docs/journey-optimizer/using/data-management/datasets/export-datasets

A production connector needs actual sandbox credentials, API-specific mapping, pagination, incremental versions, retries, deletion reconciliation and integration tests. No claim of Adobe certification or working live connectivity is made.
