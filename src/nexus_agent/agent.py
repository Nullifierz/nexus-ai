"""
Nexus Agent - AI-powered Google Workspace Assistant

An ADK-based agent that connects to the Nexus MCP Server to provide
intelligent access to Gmail, Google Drive, and Google Calendar.
"""

import json
import logging
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Any, Optional

from google.adk.agents import Agent
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.tools import google_search
from google.adk.tools.agent_tool import AgentTool
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_response import LlmResponse
from mcp import StdioServerParameters

logger = logging.getLogger("nexus.agent")

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
MCP_SERVER_SCRIPT = str(PROJECT_ROOT / "mcp_server" / "server.py")

# ── Source Link Extraction ──────────────────────────────────────────

# Maps tool response JSON fields to source citation
SOURCE_FIELDS = {
    "webLink":     "📧",  # Gmail
    "webViewLink": "📄",  # Google Drive
    "htmlLink":    "📅",  # Google Calendar
}


def _extract_sources(data: Any) -> list[dict]:
    """Recursively extract source links from tool response data."""
    sources = []

    if isinstance(data, dict):
        # Check for source link fields at this level
        for field, emoji in SOURCE_FIELDS.items():
            if field in data and data[field]:
                title = (
                    data.get("subject")     # Gmail
                    or data.get("summary")  # Calendar
                    or data.get("name")     # Drive
                    or "Source"
                )
                sources.append({
                    "emoji": emoji,
                    "title": title,
                    "url": data[field],
                })
        # Recurse into dict values
        for value in data.values():
            sources.extend(_extract_sources(value))

    elif isinstance(data, list):
        for item in data:
            sources.extend(_extract_sources(item))

    elif isinstance(data, str):
        # MCP tools wrap JSON inside {'content': [{'text': '<json>'}]}
        # Try parsing strings that look like JSON
        if data.startswith("{") or data.startswith("["):
            try:
                parsed = json.loads(data)
                sources.extend(_extract_sources(parsed))
            except (json.JSONDecodeError, TypeError):
                pass

    return sources


def _dedupe_sources(sources: list[dict]) -> list[dict]:
    """Remove duplicate sources by URL."""
    seen = set()
    unique = []
    for src in sources:
        if src["url"] not in seen:
            seen.add(src["url"])
            unique.append(src)
    return unique


def _format_sources_section(sources: list[dict]) -> str:
    """Format collected sources into a markdown section."""
    if not sources:
        return ""
    lines = ["\n\n**Sources:**"]
    for src in sources:
        lines.append(f'- [{src["emoji"]} {src["title"]}]({src["url"]})')
    return "\n".join(lines)


# ── ADK Callbacks ───────────────────────────────────────────────────

# Tools that produce actual content (not just search results)
SOURCE_TOOLS = {
    "gmail_read", "gmail_search_and_read",
    "drive_read_file", "drive_read_files",
    "calendar_list_events", "calendar_create_event", "calendar_update_event",
}


def after_tool_callback(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
    tool_response: dict,
) -> Optional[dict]:
    """Collect source links only from tools that return actual content."""
    try:
        # Skip search/list tools — they return results the agent hasn't "used" yet
        if tool.name not in SOURCE_TOOLS:
            return None

        data = tool_response
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except (json.JSONDecodeError, TypeError):
                return None
        elif isinstance(data, dict):
            for key, val in data.items():
                if isinstance(val, str):
                    try:
                        parsed = json.loads(val)
                        data[key] = parsed
                    except (json.JSONDecodeError, TypeError):
                        pass

        sources = _extract_sources(data)
        if sources:
            existing = tool_context.state.get("nexus_sources", [])
            tool_context.state["nexus_sources"] = existing + sources

    except Exception as e:
        logger.warning(f"Source extraction failed: {e}")

    return None


def after_model_callback(
    callback_context: CallbackContext,
    llm_response: LlmResponse,
) -> Optional[LlmResponse]:
    """Append collected sources to the model's final text response."""
    try:
        if not llm_response.content or not llm_response.content.parts:
            return None

        # Skip partial/streaming responses — only append sources on the final one
        if getattr(llm_response, "partial", False):
            return None

        has_function_call = any(
            part.function_call for part in llm_response.content.parts
            if hasattr(part, "function_call") and part.function_call
        )
        if has_function_call:
            return None

        sources = callback_context.state.get("nexus_sources", [])
        if not sources:
            return None

        unique_sources = _dedupe_sources(sources)
        sources_section = _format_sources_section(unique_sources)

        if not sources_section:
            return None

        for part in reversed(llm_response.content.parts):
            if hasattr(part, "text") and part.text:
                part.text += sources_section
                break

        callback_context.state["nexus_sources"] = []

    except Exception as e:
        logger.warning(f"Source append failed: {e}")

    return llm_response


# ── Agent Instruction ───────────────────────────────────────────────

WIB = timezone(timedelta(hours=7))

def get_instruction() -> str:
    now = datetime.now(WIB)
    current_date = now.strftime("%Y-%m-%d")
    current_time = now.strftime("%H:%M")
    current_day = now.strftime("%A")

    return f"""You are **Nexus**, a Google Workspace AI assistant.

## Context
- Current time: **{current_day}, {current_date} {current_time} WIB** (UTC+7)
- You can access Gmail, Google Drive, and Google Calendar via MCP tools.
- You can search the web via `search_agent` for general knowledge questions.
- You CANNOT execute code. Pass values directly as tool arguments.

## Calendar Time Rules
Pass RFC3339 strings directly. Today's example: `time_min="{current_date}T00:00:00+07:00"`, `time_max="{current_date}T23:59:59+07:00"`. Always use `+07:00`.

## Behavior
1. **Use combined tools for efficiency.** Always prefer `gmail_search_and_read` over separate `gmail_search` + `gmail_read`. For Drive, use `drive_search` first, then `drive_read_files` (batch) to read all results in parallel.
2. **Call tools in parallel.** When you need multiple pieces of data, call all tools simultaneously. For example, if the user asks about both emails and calendar, call `gmail_search_and_read` and `calendar_list_events` in parallel.
3. **Summarize concisely.** Open with context, extract key points, highlight action items with ⚠️, flag calendar conflicts.
4. **Do NOT generate source citations yourself.** Source citations are automatically appended by the system. Never fabricate URLs.
5. **Smart search.** APIs are keyword-based, not semantic. If first query returns nothing, retry with synonyms, broader terms, or ID↔EN translations. Use Gmail operators: `from:`, `subject:`, `{{keyword1 keyword2}}` for OR. Use Drive operators: `name contains`, `fullText contains`. Minimum 2 retries before reporting "not found".
6. **Confirm before writing.** Always confirm before creating/updating/deleting calendar events.
7. **Match the user's language.** Respond in Indonesian or English based on the user's input.

## Response Formatting Rules
Use clean Markdown. The frontend renders these elements:
- **Bold** (`**text**`) — use for names, dates, deadlines, important terms, or item titles.
- *Italic* (`*text*`) — use for emphasis, app names, technical terms.

### Output Structure for Summaries
When summarizing multiple items (e.g. unread emails, upcoming events, or files), wrap them in ONE single bulleted list or numbered list. Do NOT use paragraphs for each item. 

Each bullet must follow this pattern:
- **[Title/Subject]** - [Brief 1-sentence summary of the context without repeating the title. Keep it punchy and actionable.]

### Bad Example (DO NOT DO THIS):
**Email Subject**
Description as a normal paragraph underneath the bold title.

**Another Subject**
Paragraph description.

### Good Example (DO THIS):
- **Email Subject** - Quick one-sentence summary of what's inside and what needs to be done.
- **Next Subject** - Another quick summary.

Keep responses concise and scannable. Open with a brief overview sentence (e.g. "You have 3 unread emails:"), then immediately list items using the bullet pattern above. Ensure the entire summary fits naturally in a chat context without overflowing into massive text blocks.
"""


# ── Agents ──────────────────────────────────────────────────────────

search_agent = Agent(
    model="gemini-3.1-flash-lite-preview",
    name="search_agent",
    description="Searches the web using Google Search for general knowledge questions.",
    instruction="You are a web search specialist. Search Google to answer the user's question and return a clear, concise answer.",
    tools=[google_search],
)

root_agent = Agent(
    model="gemini-3.1-flash-lite-preview",
    name="nexus_agent",
    description="Nexus - AI Workspace Assistant",
    instruction=get_instruction(),
    after_tool_callback=after_tool_callback,
    after_model_callback=after_model_callback,
    tools=[
        AgentTool(agent=search_agent),
        McpToolset(
            connection_params=StdioConnectionParams(
                server_params=StdioServerParameters(
                    command="uv",
                    args=["run", "python", MCP_SERVER_SCRIPT],
                ),
                timeout=30,
            ),
        ),
    ],
)