# OneNote Troubleshooting Pipeline

This project reads pages from a SharePoint-hosted OneNote notebook, converts OneNote HTML into clean markdown, stores page and chunk records in Delta Lake, builds a local retrieval index, and exposes a small FastAPI chat API for troubleshooting questions.

It supports two ingestion routes:

- **Microsoft Graph ingestion** for the long-term production pattern.
- **Logic App/export ingestion** so development can start even before a dedicated Graph app registration is approved.

The provided OneNote URL is already in `.env.example`:

```text
https://riotinto.sharepoint.com/sites/ORDW/_layouts/Doc.aspx?sourcedoc={13C2CE08-9AD7-470A-9269-49B5BCE14107}&end=()&end
```

The pipeline parses this as:

- SharePoint host: `riotinto.sharepoint.com`
- Site path: `/sites/ORDW`
- Source document GUID: `13C2CE08-9AD7-470A-9269-49B5BCE14107`

Graph authentication is still required to read the actual notebook content.

## Architecture

```mermaid
flowchart LR
    A["SharePoint OneNote URL"] --> B["Microsoft Graph OneNote API"]
    B --> C["HTML page content"]
    C --> D["Markdown cleaner"]
    D --> E["Delta Lake pages table"]
    D --> F["Markdown chunker"]
    F --> G["Delta Lake chunks table"]
    G --> H["TF-IDF retrieval index"]
    H --> I["FastAPI /chat"]
```

## Microsoft Graph Setup

Create an app registration in Microsoft Entra ID and grant delegated Graph permissions:

- `Notes.Read.All`
- `Sites.Read.All`
- `offline_access`

For unattended service runs, switch `GRAPH_AUTH_MODE` to `client_credentials`, set `GRAPH_CLIENT_SECRET`, and make sure the application permissions are consented by an administrator.

## Install

```powershell
cd C:\Users\Rupesh.Potharlanka\Documents\Codex\2026-06-26\create-a-python-pipeline-that-reads\outputs\ORDW\Agent\KnowledgeBase
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[llm,dev]"
copy .env.example .env
```

Edit `.env` with your tenant ID and app registration client ID.

## Run The Pipeline

### Option A: Logic App Or Manual Export

Use this path while Graph app-registration access is being arranged. Logic App, Power Automate, or a manual export writes one JSON file per OneNote page using:

- `docs/logic-app-page-export.schema.json`
- `docs/logic-app-page-export.example.json`

Ingest a local export folder:

```powershell
onenote-pipeline ingest-export --env .env data/exports
onenote-pipeline build-index --env .env
onenote-pipeline push-search --env .env
```

Or sync exports from Azure Blob Storage first:

```powershell
onenote-pipeline sync-blob-exports --env .env --output-dir data/exports
onenote-pipeline ingest-export --env .env data/exports
onenote-pipeline build-index --env .env
onenote-pipeline push-search --env .env
```

### Option B: Microsoft Graph

Ingest OneNote pages and write Delta tables:

```powershell
onenote-pipeline ingest --env .env
```

Build or rebuild the retrieval index:

```powershell
onenote-pipeline build-index --env .env
```

Run both steps:

```powershell
onenote-pipeline run-all --env .env
```

Limit the first ingestion while testing:

```powershell
onenote-pipeline run-all --env .env --limit 25
```

## Run The Chat API

```powershell
uvicorn onenote_troubleshooting.api:app --host 127.0.0.1 --port 8000
```

Ask a question:

```powershell
curl -X POST http://127.0.0.1:8000/chat `
  -H "Content-Type: application/json" `
  -d "{\"question\":\"How do I troubleshoot a failed refresh?\",\"top_k\":5}"
```

Search without answer generation:

```powershell
curl -X POST http://127.0.0.1:8000/search `
  -H "Content-Type: application/json" `
  -d "{\"query\":\"failed refresh\",\"top_k\":5}"
```

By default, `/chat` gives a retrieval-grounded extractive answer with citations. If `OPENAI_API_KEY` is set, it will use the configured `CHAT_MODEL` to produce a synthesized answer from the retrieved OneNote context.

For local development, keep:

```env
RETRIEVAL_BACKEND=local
```

For the Azure RAG deployment, switch the API to Azure AI Search:

```env
RETRIEVAL_BACKEND=azure_search
AZURE_SEARCH_ENDPOINT=https://your-search-service.search.windows.net
AZURE_SEARCH_INDEX_NAME=ordw-knowledge-base
AZURE_SEARCH_QUERY_KEY=your-query-key
```

## Where To Run It

Use Databricks for the scheduled ingestion and indexing job if ORDW already uses Databricks or ADLS for governed data workloads. The Delta tables produced here are directly compatible with that pattern, and the job can run on a small job cluster.

Use Azure Container Apps or Azure App Service for the chat API. Keep the API separate from the batch ingestion job so user questions are not tied to notebook refresh runtime.

Recommended production split:

- Databricks Workflow: `onenote-pipeline run-all --env /dbfs/FileStore/ordw/kb/.env`
- Delta storage: ADLS path or Unity Catalog managed external location
- Search: Azure AI Search index populated with `onenote-pipeline push-search --env .env`
- Chat API: containerized FastAPI app with read access to the retrieval index or Azure AI Search
- Secrets: Azure Key Vault-backed Databricks secrets and managed identity where possible

If Databricks is not already part of the ORDW operating model, use Azure Container Apps Jobs for scheduled ingestion and Azure Container Apps or App Service for the chat API.

## Delta Outputs

The default local outputs are:

- `data/delta/pages`: one row per OneNote page, including clean markdown.
- `data/delta/chunks`: retrieval chunks derived from the markdown.
- `data/index/troubleshooting_index.joblib`: serialized TF-IDF index.

## Notes

- The `sourcedoc` GUID from the SharePoint link is stored on each page row as lineage metadata.
- The pipeline enumerates pages for the resolved SharePoint site through Microsoft Graph. If the link opens a specific notebook or section, you can narrow results later by adding section or notebook filtering in `OneNoteReader.list_pages`.
- For production use, run ingestion on a schedule and keep `mode=overwrite` unless you add merge/upsert logic keyed by page ID and last-modified timestamp.
