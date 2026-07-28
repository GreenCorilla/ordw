from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import Settings


@dataclass
class BlobSyncResult:
    files_downloaded: int
    output_dir: str


class BlobExportSource:
    """Download Logic App export JSON files from Azure Blob Storage."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def download_exports(self, output_dir: Path) -> BlobSyncResult:
        account_url = self.settings.azure_storage_account_url
        container = self.settings.azure_storage_container
        prefix = self.settings.azure_storage_prefix
        if not account_url or not container:
            raise ValueError("AZURE_STORAGE_ACCOUNT_URL and AZURE_STORAGE_CONTAINER are required.")

        try:
            from azure.identity import DefaultAzureCredential
            from azure.storage.blob import BlobServiceClient
        except ImportError as exc:
            raise RuntimeError(
                "Install azure-identity and azure-storage-blob to download Logic App exports."
            ) from exc

        output_dir.mkdir(parents=True, exist_ok=True)
        service_client = BlobServiceClient(account_url=account_url, credential=DefaultAzureCredential())
        container_client = service_client.get_container_client(container)

        count = 0
        for blob in container_client.list_blobs(name_starts_with=prefix):
            if not blob.name.lower().endswith(".json"):
                continue
            destination = output_dir / blob.name[len(prefix) :].lstrip("/\\")
            destination.parent.mkdir(parents=True, exist_ok=True)
            data = container_client.download_blob(blob.name).readall()
            destination.write_bytes(data)
            count += 1

        return BlobSyncResult(files_downloaded=count, output_dir=str(output_dir))
