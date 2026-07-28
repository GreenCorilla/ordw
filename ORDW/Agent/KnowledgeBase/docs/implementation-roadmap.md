# ORDW RAG Implementation Roadmap

## Phase 1 - Prove The RAG Loop Without Graph App Registration

Goal: validate the markdown, Delta, Azure AI Search, and chat API flow before IT grants a dedicated Microsoft Graph app.

1. Create a storage account/container for knowledge-base exports.
2. Build a Logic App or Power Automate flow that reads OneNote content using an approved user/service connection.
3. Write one JSON file per OneNote page using `docs/logic-app-page-export.schema.json`.
4. Run:

   ```powershell
   onenote-pipeline sync-blob-exports --env .env --output-dir data/exports
   onenote-pipeline ingest-export --env .env data/exports
   onenote-pipeline build-index --env .env
   onenote-pipeline push-search --env .env
   ```

5. Run the chat API:

   ```powershell
   uvicorn onenote_troubleshooting.api:app --host 127.0.0.1 --port 8000
   ```

## Phase 2 - Production Ingestion

Goal: remove user-owned/manual connections and run unattended.

1. Ask IT for a dedicated Entra app registration or managed identity pattern.
2. Grant read-only access to the ORDW SharePoint site and OneNote pages.
3. Run the Microsoft Graph ingestion path:

   ```powershell
   onenote-pipeline run-all --env .env
   onenote-pipeline push-search --env .env
   ```

## Phase 3 - Team Front End

Goal: expose a supported ORDW team experience.

1. Host the FastAPI service in Azure Container Apps or Azure App Service.
2. Put Azure API Management in front if enterprise policy requires it.
3. Add a Teams bot or ChatGPT workspace app as the front end.
4. Keep citations and source URLs visible in answers.

## Platform Recommendation

If Databricks is already standard for ORDW Delta workloads, run the ingestion/indexing job there. If not, use Azure Container Apps Jobs for the scheduled pipeline and Azure AI Search for retrieval. Avoid introducing Databricks solely for this bot unless you also need Unity Catalog, notebook lineage, or larger data engineering integration.
