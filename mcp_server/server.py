import sys
from pathlib import Path
from mcp.server.fastmcp import FastMCP

PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from mcp_server.services.base import handle_api_error
from mcp_server.services.gmail_service import GmailService
from mcp_server.services.drive_service import DriveService
from mcp_server.services.calendar_service import CalendarService

mcp = FastMCP(
    "Nexus Workspace Server",
    instructions=(
        "MCP server for Google Workspace integration. "
        "Provides tools for Gmail (search, read, attachments), "
        "Google Drive (search, read, folder listing), and "
        "Google Calendar (list, create, update, delete events)."
    ),
)

# ═══════════════════════════════════════════════════════════════════════════════
# GMAIL TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
@handle_api_error
def gmail_search(query: str, max_results: int = 5) -> str:
    """
    Search Gmail messages using Gmail query syntax.

    Args:
        query: Gmail search query (e.g., 'from:boss@company.com', 'is:unread').
        max_results: Maximum number of results to return (default: 5).

    Returns:
        JSON with list of email summaries (id, subject, from, date, snippet).
    """
    return GmailService.search(query, max_results)


@mcp.tool()
@handle_api_error
def gmail_read(message_id: str) -> str:
    """
    Read the full content of a specific Gmail message by its ID.

    Args:
        message_id: The Gmail message ID (obtained from gmail_search).

    Returns:
        JSON with full email content (subject, from, to, date, body).
    """
    return GmailService.read(message_id)


@mcp.tool()
@handle_api_error
def gmail_list_attachments(message_id: str) -> str:
    """
    List all attachments in a specific Gmail message.

    Args:
        message_id: The Gmail message ID (obtained from gmail_search).

    Returns:
        JSON with list of attachments (filename, mimeType, size).
    """
    return GmailService.list_attachments(message_id)


@mcp.tool()
@handle_api_error
def gmail_search_and_read(query: str, max_results: int = 5) -> str:
    """
    Search Gmail and read the full content of every matching email in one call.
    Preferred over separate gmail_search + gmail_read for efficiency.

    Args:
        query: Gmail search query (e.g., 'from:boss@company.com', 'subject:report').
        max_results: Maximum number of emails to search and read (default: 5).

    Returns:
        JSON with list of full emails (id, subject, from, to, date, body, webLink).
    """
    return GmailService.search_and_read(query, max_results)


# ═══════════════════════════════════════════════════════════════════════════════
# GOOGLE DRIVE TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
@handle_api_error
def drive_search(query: str, max_results: int = 10) -> str:
    """
    Search for files in Google Drive.

    Args:
        query: Google Drive query (e.g., "name contains 'report'", "fullText contains 'budget'").
        max_results: Maximum number of files to return (default: 10).

    Returns:
        JSON with list of matching files (id, name, mimeType, modifiedTime, webViewLink).
    """
    return DriveService.search(query, max_results)


@mcp.tool()
@handle_api_error
def drive_read_file(file_id: str) -> str:
    """
    Read the text content of a Google Drive file (Docs, Sheets, Slides, or plain text).

    Args:
        file_id: The Google Drive file ID (obtained from drive_search).

    Returns:
        JSON with file name, mime type, and text content.
    """
    return DriveService.read_file(file_id)


@mcp.tool()
@handle_api_error
def drive_read_files(file_ids: str) -> str:
    """
    Read multiple Google Drive files in parallel. Much faster than calling
    drive_read_file multiple times. Use after drive_search to read all results.

    Args:
        file_ids: Comma-separated file IDs (e.g., 'id1,id2,id3').

    Returns:
        JSON with list of file contents (name, mimeType, content, webViewLink).
    """
    ids = [fid.strip() for fid in file_ids.split(",") if fid.strip()]
    return DriveService.read_files(ids)


@mcp.tool()
@handle_api_error
def drive_list_folder(folder_id: str, max_results: int = 20) -> str:
    """
    List all files inside a specific Google Drive folder.

    Args:
        folder_id: The Google Drive folder ID.
        max_results: Maximum number of files to return (default: 20).

    Returns:
        JSON with list of files in the folder (id, name, mimeType, modifiedTime).
    """
    return DriveService.list_folder(folder_id, max_results)

# ═══════════════════════════════════════════════════════════════════════════════
# GOOGLE CALENDAR TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
@handle_api_error
def calendar_list_events(
    max_results: int = 10,
    time_min: str = "",
    time_max: str = "",
    calendar_id: str = "primary",
) -> str:
    """
    List upcoming events from Google Calendar.

    Args:
        max_results: Maximum number of events to return (default: 10).
        time_min: Start time filter in RFC3339 format. Empty = now.
        time_max: End time filter in RFC3339 format. Empty = no upper bound.
        calendar_id: Calendar ID to query (default: 'primary').

    Returns:
        JSON with list of events (id, summary, start, end, location, attendees).
    """
    return CalendarService.list_events(max_results, time_min, time_max, calendar_id)


@mcp.tool()
@handle_api_error
def calendar_create_event(
    summary: str,
    start_time: str,
    end_time: str,
    description: str = "",
    location: str = "",
    attendees: str = "",
    calendar_id: str = "primary",
) -> str:
    """
    Create a new event in Google Calendar.

    Args:
        summary: Title of the event.
        start_time: Start time in RFC3339 format (e.g., '2025-06-15T10:00:00+07:00').
        end_time: End time in RFC3339 format.
        description: Optional description/notes.
        location: Optional location string.
        attendees: Comma-separated email addresses (e.g., 'a@x.com,b@x.com').
        calendar_id: Calendar ID (default: 'primary').

    Returns:
        JSON confirming event creation with event ID and link.
    """
    return CalendarService.create_event(
        summary, start_time, end_time, description, location, attendees, calendar_id
    )


@mcp.tool()
@handle_api_error
def calendar_update_event(
    event_id: str,
    summary: str = "",
    start_time: str = "",
    end_time: str = "",
    description: str = "",
    location: str = "",
    attendees: str = "",
    calendar_id: str = "primary",
) -> str:
    """
    Update an existing calendar event. Only non-empty fields will be changed.

    Args:
        event_id: The Calendar event ID (obtained from calendar_list_events).
        summary: New title (empty = keep current).
        start_time: New start time in RFC3339 format (empty = keep current).
        end_time: New end time in RFC3339 format (empty = keep current).
        description: New description (empty = keep current).
        location: New location (empty = keep current).
        attendees: New comma-separated attendee emails (empty = keep current).
        calendar_id: Calendar ID (default: 'primary').

    Returns:
        JSON confirming event update with event ID and link.
    """
    return CalendarService.update_event(
        event_id, summary, start_time, end_time, description, location, attendees, calendar_id
    )


@mcp.tool()
@handle_api_error
def calendar_delete_event(event_id: str, calendar_id: str = "primary") -> str:
    """
    Delete/cancel a calendar event.

    Args:
        event_id: The Calendar event ID (obtained from calendar_list_events).
        calendar_id: Calendar ID (default: 'primary').

    Returns:
        JSON confirming the event was deleted.
    """
    return CalendarService.delete_event(event_id, calendar_id)


if __name__ == "__main__":
    mcp.run()
