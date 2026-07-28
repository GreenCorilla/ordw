from __future__ import annotations

import argparse
import json
from pathlib import Path

from .azure_search import AzureSearchIndexer
from .blob_io import BlobExportSource
from .chat import TroubleshootingChat
from .config import load_settings
from .export_ingest import ExportIngestPipeline
from .pipeline import OneNotePipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="OneNote troubleshooting pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest = subparsers.add_parser("ingest", help="Fetch OneNote pages and write Delta tables")
    ingest.add_argument("--env", type=Path, default=None, help="Path to .env file")
    ingest.add_argument("--modified-since", default=None, help="ISO timestamp for incremental reads")
    ingest.add_argument("--limit", type=int, default=None, help="Limit pages for a test run")
    ingest.add_argument("--mode", choices=["overwrite", "append"], default="overwrite")

    build_index = subparsers.add_parser("build-index", help="Build retrieval index from Delta chunks")
    build_index.add_argument("--env", type=Path, default=None, help="Path to .env file")
    build_index.set_defaults(command="build-index")

    run_all = subparsers.add_parser("run-all", help="Ingest and rebuild the retrieval index")
    run_all.add_argument("--env", type=Path, default=None, help="Path to .env file")
    run_all.add_argument("--modified-since", default=None, help="ISO timestamp for incremental reads")
    run_all.add_argument("--limit", type=int, default=None, help="Limit pages for a test run")
    run_all.add_argument("--mode", choices=["overwrite", "append"], default="overwrite")

    chat = subparsers.add_parser("chat", help="Ask a local troubleshooting question")
    chat.add_argument("--env", type=Path, default=None, help="Path to .env file")
    chat.add_argument("question")
    chat.add_argument("--top-k", type=int, default=5)

    ingest_export = subparsers.add_parser(
        "ingest-export",
        help="Read OneNote export JSON files and write Delta tables",
    )
    ingest_export.add_argument("--env", type=Path, default=None, help="Path to .env file")
    ingest_export.add_argument("source_path", type=Path, help="JSON file or directory of export JSON files")
    ingest_export.add_argument("--mode", choices=["overwrite", "append"], default="overwrite")

    sync_blob = subparsers.add_parser(
        "sync-blob-exports",
        help="Download OneNote export JSON files from Azure Blob Storage",
    )
    sync_blob.add_argument("--env", type=Path, default=None, help="Path to .env file")
    sync_blob.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/exports"),
        help="Local folder for downloaded export JSON files",
    )

    push_search = subparsers.add_parser(
        "push-search",
        help="Create or update Azure AI Search index and upload Delta chunks",
    )
    push_search.add_argument("--env", type=Path, default=None, help="Path to .env file")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = load_settings(args.env)

    if args.command == "ingest":
        result = OneNotePipeline(settings).ingest(
            modified_since=args.modified_since,
            limit=args.limit,
            mode=args.mode,
        )
        print(json.dumps(result.__dict__, indent=2))
        return 0

    if args.command == "build-index":
        result = OneNotePipeline(settings).build_index()
        print(json.dumps(result.__dict__, indent=2))
        return 0

    if args.command == "run-all":
        ingest_result, index_result = OneNotePipeline(settings).run_all(
            modified_since=args.modified_since,
            limit=args.limit,
            mode=args.mode,
        )
        print(
            json.dumps(
                {
                    "ingest": ingest_result.__dict__,
                    "index": index_result.__dict__,
                },
                indent=2,
            )
        )
        return 0

    if args.command == "chat":
        result = TroubleshootingChat(settings).answer(args.question, top_k=args.top_k)
        print(json.dumps(result.to_dict(), indent=2))
        return 0

    if args.command == "ingest-export":
        result = ExportIngestPipeline(settings).ingest_path(args.source_path, mode=args.mode)
        print(json.dumps(result.__dict__, indent=2))
        return 0

    if args.command == "sync-blob-exports":
        result = BlobExportSource(settings).download_exports(args.output_dir)
        print(json.dumps(result.__dict__, indent=2))
        return 0

    if args.command == "push-search":
        result = AzureSearchIndexer(settings).push_delta_chunks()
        print(json.dumps(result.__dict__, indent=2))
        return 0

    raise ValueError(f"Unhandled command: {args.command}")


if __name__ == "__main__":
    raise SystemExit(main())
