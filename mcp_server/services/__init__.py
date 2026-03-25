"""
ServiceFactory — Factory + Singleton Pattern.

Provides cached Google API service client instances to avoid
rebuilding the client on every tool call.
"""

import logging
from googleapiclient.discovery import build
from mcp_server.auth import get_credentials

logger = logging.getLogger("nexus.mcp")


class ServiceFactory:
    """
    Factory + Singleton Pattern for Google API service clients.

    Caches authenticated service instances per (api, version) pair.
    Re-creates services when credentials are refreshed.

    Usage:
        service = ServiceFactory.get("gmail", "v1")
    """

    _instances: dict[tuple[str, str], object] = {}

    @classmethod
    def get(cls, api: str, version: str):
        """
        Get or create a cached Google API service client.

        Args:
            api: Google API name (e.g., 'gmail', 'drive', 'calendar').
            version: API version (e.g., 'v1', 'v3').

        Returns:
            Authenticated Google API service resource.
        """
        key = (api, version)

        if key not in cls._instances:
            logger.info(f"ServiceFactory: creating {api} {version} client")
            creds = get_credentials()
            cls._instances[key] = build(api, version, credentials=creds)

        return cls._instances[key]

    @classmethod
    def clear_cache(cls):
        """Clear all cached service instances (e.g., after re-authentication)."""
        cls._instances.clear()
        logger.info("ServiceFactory: cache cleared")
