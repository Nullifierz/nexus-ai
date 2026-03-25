import json
import base64
import logging

from mcp_server.services import ServiceFactory
from mcp_server.services.base import json_response

logger = logging.getLogger("nexus.mcp")


class GmailService:
    """Gmail API v1."""

    API_NAME = "gmail"
    API_VERSION = "v1"
    GMAIL_WEB_URL = "https://mail.google.com/mail/u/0/#inbox"

    @classmethod
    def _service(cls):
        return ServiceFactory.get(cls.API_NAME, cls.API_VERSION)

    @classmethod
    def _extract_headers(cls, payload: dict) -> dict[str, str]:
        return {
            h["name"]: h["value"]
            for h in payload.get("headers", [])
        }

    @classmethod
    def _extract_body(cls, payload: dict) -> str:
        """
        Recursively extract the plain text body from a Gmail message payload.
        Handles both simple and multipart MIME structures.
        """
        if payload.get("mimeType") == "text/plain":
            data = payload.get("body", {}).get("data", "")
            if data:
                return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")

        for part in payload.get("parts", []):
            body = cls._extract_body(part)
            if body:
                return body
        data = payload.get("body", {}).get("data", "")
        if data:
            return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")

        return ""

    @classmethod
    def search(cls, query: str, max_results: int = 5) -> str:
        """Search Gmail messages and return summaries."""
        service = cls._service()
        results = service.users().messages().list(
            userId="me", q=query, maxResults=max_results
        ).execute()

        messages = results.get("messages", [])
        if not messages:
            return json_response(data=[], message="No emails found matching the query.")

        summaries = []
        for msg in messages:
            detail = service.users().messages().get(
                userId="me", id=msg["id"], format="metadata",
                metadataHeaders=["Subject", "From", "Date"]
            ).execute()

            headers = cls._extract_headers(detail.get("payload", {}))
            summaries.append({
                "id": msg["id"],
                "subject": headers.get("Subject", "(no subject)"),
                "from": headers.get("From", "(unknown)"),
                "date": headers.get("Date", "(unknown)"),
                "snippet": detail.get("snippet", ""),
                "webLink": f"{cls.GMAIL_WEB_URL}/{msg['id']}",
            })

        return json_response(data=summaries)

    @classmethod
    def read(cls, message_id: str) -> str:
        """Read the full content of a specific email."""
        service = cls._service()
        message = service.users().messages().get(
            userId="me", id=message_id, format="full"
        ).execute()

        payload = message.get("payload", {})
        headers = cls._extract_headers(payload)
        body = cls._extract_body(payload)

        return json_response(data={
            "subject": headers.get("Subject", "(no subject)"),
            "from": headers.get("From", "(unknown)"),
            "to": headers.get("To", "(unknown)"),
            "date": headers.get("Date", "(unknown)"),
            "body": body,
            "webLink": f"{cls.GMAIL_WEB_URL}/{message_id}",
        })

    @classmethod
    def list_attachments(cls, message_id: str) -> str:
        """List all attachments in a specific email."""
        service = cls._service()
        message = service.users().messages().get(
            userId="me", id=message_id, format="full"
        ).execute()

        attachments = []

        def _scan_parts(parts: list):
            for part in parts:
                filename = part.get("filename", "")
                if filename:
                    attachments.append({
                        "filename": filename,
                        "mimeType": part.get("mimeType", "unknown"),
                        "size": part.get("body", {}).get("size", 0),
                        "attachmentId": part.get("body", {}).get("attachmentId", ""),
                    })
                if "parts" in part:
                    _scan_parts(part["parts"])

        payload = message.get("payload", {})
        if "parts" in payload:
            _scan_parts(payload["parts"])

        if not attachments:
            return json_response(data=[], message="No attachments found in this email.")

        return json_response(data=attachments)

    @classmethod
    def search_and_read(cls, query: str, max_results: int = 5) -> str:
        """Search Gmail and read full content of each result in one call."""
        service = cls._service()
        results = service.users().messages().list(
            userId="me", q=query, maxResults=max_results
        ).execute()

        messages = results.get("messages", [])
        if not messages:
            return json_response(data=[], message="No emails found matching the query.")

        full_emails = []
        for msg in messages:
            detail = service.users().messages().get(
                userId="me", id=msg["id"], format="full"
            ).execute()

            payload = detail.get("payload", {})
            headers = cls._extract_headers(payload)
            body = cls._extract_body(payload)

            full_emails.append({
                "id": msg["id"],
                "subject": headers.get("Subject", "(no subject)"),
                "from": headers.get("From", "(unknown)"),
                "to": headers.get("To", "(unknown)"),
                "date": headers.get("Date", "(unknown)"),
                "body": body,
                "snippet": detail.get("snippet", ""),
                "webLink": f"{cls.GMAIL_WEB_URL}/{msg['id']}",
            })

        return json_response(data=full_emails)
