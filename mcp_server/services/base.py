"""
Base utilities for MCP server services.

Provides:
- @handle_api_error decorator (Decorator Pattern) for consistent error handling
- json_response() helper for uniform JSON output
- Structured logging configuration
"""

import json
import logging
import functools
from typing import Any

from googleapiclient.errors import HttpError
from google.auth.exceptions import RefreshError

logger = logging.getLogger("nexus.mcp")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            "[%(asctime)s] %(levelname)s %(name)s — %(message)s",
            datefmt="%H:%M:%S",
        )
    )
    logger.addHandler(handler)

def json_response(
    data: Any = None,
    *,
    error: str | None = None,
    message: str | None = None,
) -> str:
    """
    Build a consistent JSON response string.

    Args:
        data: The main payload (list, dict, etc.).
        error: Error message if something went wrong.
        message: Informational message.

    Returns:
        JSON-encoded string.
    """
    response: dict[str, Any] = {}

    if error is not None:
        response["status"] = "error"
        response["error"] = error
    else:
        response["status"] = "ok"

    if data is not None:
        response["results"] = data

    if message is not None:
        response["message"] = message

    return json.dumps(response, ensure_ascii=False)

def handle_api_error(func):
    """
    Wraps any tool function with consistent error handling.

    Catches:
    - Google API HttpError (quota, permission, not found)
    - OAuth RefreshError (expired/revoked token)
    - General exceptions

    Returns a JSON error response instead of crashing the MCP server.
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        tool_name = func.__name__
        logger.info(f"Tool called: {tool_name}")

        try:
            result = func(*args, **kwargs)
            logger.info(f"Tool completed: {tool_name}")
            return result

        except HttpError as e:
            error_msg = f"Google API error: {e.resp.status} — {e._get_reason()}"
            logger.error(f"{tool_name}: {error_msg}")
            return json_response(error=error_msg)

        except RefreshError:
            error_msg = (
                "Authentication expired or revoked. "
                "Please delete token.json and re-authenticate."
            )
            logger.error(f"{tool_name}: {error_msg}")
            return json_response(error=error_msg)

        except FileNotFoundError as e:
            logger.error(f"{tool_name}: {e}")
            return json_response(error=str(e))

        except Exception as e:
            error_msg = f"Unexpected error: {type(e).__name__}: {e}"
            logger.error(f"{tool_name}: {error_msg}")
            return json_response(error=error_msg)

    return wrapper
