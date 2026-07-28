# Deployment Notes

## Recommended Platform

Databricks is the best fit for the ingestion and indexing half of this pipeline if ORDW already uses it for Delta Lake workloads. The pipeline writes Delta tables, can run as a Databricks Workflow, and can store outputs in ADLS or a Unity Catalog external location.

If Databricks is not already standard for ORDW, use Azure Container Apps Jobs for scheduled ingestion. This keeps the solution lighter while still fitting the Azure stack.

The FastAPI chat API is better hosted as a small service rather than inside Databricks:

- Azure Container Apps for a lightweight managed container.
- Azure App Service if your team already standardizes on it.
- Azure Kubernetes Service only if ORDW already operates AKS for internal APIs.

## Production Shape

```text
Microsoft Graph OneNote API
  -> Databricks Workflow or Azure Container Apps Job
  -> Delta pages table
  -> Delta chunks table
  -> Azure AI Search index
  -> FastAPI chat service
```

Before Graph app-registration access is approved, use this temporary route:

```text
OneNote
  -> Logic App or Power Automate export
  -> JSON page files in Blob Storage
  -> Export ingestion command
  -> Delta pages/chunks
  -> Azure AI Search index
  -> FastAPI chat service
```

## Logic App Export

Have the Logic App write one JSON blob per OneNote page using:

- `docs/logic-app-page-export.schema.json`
- `docs/logic-app-page-export.example.json`

Then run:

```bash
onenote-pipeline sync-blob-exports --env /app/.env --output-dir data/exports
onenote-pipeline ingest-export --env /app/.env data/exports
onenote-pipeline build-index --env /app/.env
onenote-pipeline push-search --env /app/.env
```

## Databricks Job

Install the package on a small job cluster, configure secrets, and run:

```bash
onenote-pipeline run-all --env /dbfs/FileStore/ordw/kb/.env
```

For a first test, limit ingestion:

```bash
onenote-pipeline run-all --env /dbfs/FileStore/ordw/kb/.env --limit 25
```

Push chunks to Azure AI Search after the Delta tables are updated:

```bash
onenote-pipeline push-search --env /dbfs/FileStore/ordw/kb/.env
```

## API Hosting

Build a container from this project and run:

```bash
uvicorn onenote_troubleshooting.api:app --host 0.0.0.0 --port 8000
```

The API needs read access to one of these retrieval backends:

- `DELTA_CHUNKS_PATH`
- `RETRIEVAL_INDEX_PATH`
- Azure AI Search endpoint/index/key

For Azure AI Search retrieval, set:

```bash
RETRIEVAL_BACKEND=azure_search
AZURE_SEARCH_ENDPOINT=https://your-search-service.search.windows.net
AZURE_SEARCH_INDEX_NAME=ordw-knowledge-base
AZURE_SEARCH_QUERY_KEY=<query-key>
```

For larger scale, replace the local TF-IDF index with Azure AI Search, Databricks Vector Search, or pgvector. The current local index is intentionally simple and good for proving the flow quickly.
