import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from mcp_server.services import ServiceFactory
from mcp_server.services.base import json_response

logger = logging.getLogger("nexus.mcp")

EXPORT_STRATEGY: dict[str, str] = {
    "application/vnd.google-apps.document": "text/plain",
    "application/vnd.google-apps.spreadsheet": "text/csv",
    "application/vnd.google-apps.presentation": "text/plain",
    "application/vnd.google-apps.drawing": "image/svg+xml",
}

# File types that cannot be read/exported
UNREADABLE_TYPES = {
    "application/vnd.google-apps.folder",
    "application/vnd.google-apps.shortcut",
    "application/vnd.google-apps.map",
    "application/vnd.google-apps.form",
    "application/vnd.google-apps.site",
}


class DriveService:
    """Facade over the Google Drive API v3."""

    API_NAME = "drive"
    API_VERSION = "v3"

    @classmethod
    def _service(cls):
        return ServiceFactory.get(cls.API_NAME, cls.API_VERSION)

    @classmethod
    def search(cls, query: str, max_results: int = 10) -> str:
        """Search for files in Google Drive."""
        service = cls._service()
        results = service.files().list(
            q=query,
            pageSize=max_results,
            fields="files(id, name, mimeType, modifiedTime, webViewLink, size)",
            orderBy="modifiedTime desc",
        ).execute()

        files = results.get("files", [])
        if not files:
            return json_response(data=[], message="No files found.")

        return json_response(data=files)

    @classmethod
    def _read_single_file(cls, file_id: str) -> dict:
        """Read a single file and return its data as a dict (for parallel use)."""
        service = cls._service()

        file_meta = service.files().get(
            fileId=file_id, fields="name, mimeType, webViewLink"
        ).execute()

        mime_type = file_meta.get("mimeType", "")
        name = file_meta.get("name", "unknown")

        if mime_type in UNREADABLE_TYPES:
            return {
                "name": name,
                "mimeType": mime_type,
                "content": "(not a readable file)",
                "webViewLink": file_meta.get("webViewLink", ""),
            }

        try:
            if mime_type in EXPORT_STRATEGY:
                # Google Workspace files → export as text/csv
                export_mime = EXPORT_STRATEGY[mime_type]
                content = service.files().export(
                    fileId=file_id, mimeType=export_mime
                ).execute()
                if isinstance(content, bytes):
                    content = content.decode("utf-8", errors="replace")

            elif mime_type == "application/pdf":
                # PDF files → extract text with PyPDF2
                raw = service.files().get_media(fileId=file_id).execute()
                content = cls._extract_pdf_text(raw)

            elif mime_type.startswith("text/"):
                # Plain text files → decode directly
                raw = service.files().get_media(fileId=file_id).execute()
                content = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else str(raw)

            else:
                # Binary files (images, zip, etc.) → metadata only
                content = f"(binary file, type: {mime_type})"

            # Cap per-file content to stay within LLM token limits
            MAX_CHARS = 10_000
            if len(content) > MAX_CHARS:
                content = content[:MAX_CHARS] + f"\n\n... (truncated, showing {MAX_CHARS} of {len(content)} chars)"

        except Exception as e:
            logger.warning(f"Failed to read {name}: {e}")
            content = "(unable to read file content)"

        return {
            "name": name,
            "mimeType": mime_type,
            "content": content,
            "webViewLink": file_meta.get("webViewLink", ""),
        }

    @staticmethod
    def _extract_pdf_text(raw_bytes: bytes) -> str:
        """Extract text from PDF bytes using PyPDF2."""
        import io
        from PyPDF2 import PdfReader

        reader = PdfReader(io.BytesIO(raw_bytes))
        pages = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text and text.strip():
                pages.append(f"--- Page {i + 1} ---\n{text.strip()}")

        if not pages:
            return "(PDF has no extractable text — may contain only images/scans)"

        return "\n\n".join(pages)

    @classmethod
    def read_file(cls, file_id: str) -> str:
        """Read the text content of a Google Drive file."""
        return json_response(data=cls._read_single_file(file_id))

    @classmethod
    def read_files(cls, file_ids: list[str]) -> str:
        """Read multiple Drive files in parallel using ThreadPoolExecutor."""
        if not file_ids:
            return json_response(data=[], message="No file IDs provided.")

        results = []
        with ThreadPoolExecutor(max_workers=min(len(file_ids), 5)) as pool:
            future_to_id = {
                pool.submit(cls._read_single_file, fid): fid
                for fid in file_ids
            }
            for future in as_completed(future_to_id):
                file_id = future_to_id[future]
                try:
                    results.append(future.result())
                except Exception as e:
                    logger.warning(f"Parallel read failed for {file_id}: {e}")
                    results.append({
                        "name": file_id,
                        "content": f"(error: {e})",
                        "webViewLink": "",
                    })

        return json_response(data=results)

    @classmethod
    def list_folder(cls, folder_id: str, max_results: int = 20) -> str:
        """List all files inside a specific Google Drive folder."""
        service = cls._service()
        query = f"'{folder_id}' in parents and trashed = false"

        results = service.files().list(
            q=query,
            pageSize=max_results,
            fields="files(id, name, mimeType, modifiedTime, size, webViewLink)",
            orderBy="name asc",
        ).execute()

        files = results.get("files", [])
        if not files:
            return json_response(data=[], message="Folder is empty or not found.")

        return json_response(data=files)
