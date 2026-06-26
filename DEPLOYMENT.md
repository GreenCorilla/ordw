# Deployment Notes

## Recommended Platform

Databricks is the best fit for the ingestion and indexing half of this pipeline if ORDW already uses it for Delta Lake workloads. The pipeline writes Delta tables, can run as a Databricks Workflow, and can store outputs in ADLS or a Unity Catalog external location.

The FastAPI chat API is better hosted as a small service rather than inside Databricks:

- Azure Container Apps for a lightweight managed container.
- Azure App Service if your team already standardizes on it.
- Azure Kubernetes Service only if ORDW already operates AKS for internal APIs.

## Production Shape

```text
Microsoft Graph OneNote API
  -> Databricks Workflow
  -> Delta pages table
  -> Delta chunks table
  -> retrieval index artifact
  -> FastAPI chat service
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

## API Hosting

Build a container from this project and run:

```bash
uvicorn onenote_troubleshooting.api:app --host 0.0.0.0 --port 8000
```

The API needs read access to:

- `DELTA_CHUNKS_PATH`
- `RETRIEVAL_INDEX_PATH`

For larger scale, replace the local TF-IDF index with Azure AI Search, Databricks Vector Search, or pgvector. The current local index is intentionally simple and good for proving the flow quickly.
