import logging
from datetime import datetime, timezone

from mcp_server.services import ServiceFactory
from mcp_server.services.base import json_response

logger = logging.getLogger("nexus.mcp")


class CalendarService:
    """Google Calendar API v3."""

    API_NAME = "calendar"
    API_VERSION = "v3"

    @classmethod
    def _service(cls):
        return ServiceFactory.get(cls.API_NAME, cls.API_VERSION)

    @classmethod
    def _parse_attendees(cls, attendees_str: str) -> list[dict]:
        """Parse a comma-separated attendees string into API format."""
        if not attendees_str:
            return []
        return [
            {"email": email.strip()}
            for email in attendees_str.split(",")
            if email.strip()
        ]

    @classmethod
    def _format_event(cls, event: dict) -> dict:
        """Extract relevant fields from a raw Calendar event."""
        start = event.get("start", {})
        end = event.get("end", {})
        return {
            "id": event.get("id"),
            "summary": event.get("summary", "(no title)"),
            "start": start.get("dateTime", start.get("date", "")),
            "end": end.get("dateTime", end.get("date", "")),
            "location": event.get("location", ""),
            "description": event.get("description", ""),
            "attendees": [a.get("email", "") for a in event.get("attendees", [])],
            "htmlLink": event.get("htmlLink", ""),
        }

    @classmethod
    def list_events(
        cls,
        max_results: int = 10,
        time_min: str = "",
        time_max: str = "",
        calendar_id: str = "primary",
    ) -> str:
        """List upcoming events from Google Calendar."""
        service = cls._service()

        if not time_min:
            time_min = datetime.now(timezone.utc).isoformat()

        params = {
            "calendarId": calendar_id,
            "maxResults": max_results,
            "singleEvents": True,
            "orderBy": "startTime",
            "timeMin": time_min,
        }
        if time_max:
            params["timeMax"] = time_max

        results = service.events().list(**params).execute()
        events = results.get("items", [])

        if not events:
            return json_response(data=[], message="No upcoming events found.")

        return json_response(data=[cls._format_event(e) for e in events])

    @classmethod
    def create_event(
        cls,
        summary: str,
        start_time: str,
        end_time: str,
        description: str = "",
        location: str = "",
        attendees: str = "",
        calendar_id: str = "primary",
    ) -> str:
        """Create a new event in Google Calendar."""
        service = cls._service()

        event_body: dict = {
            "summary": summary,
            "start": {"dateTime": start_time},
            "end": {"dateTime": end_time},
        }
        if description:
            event_body["description"] = description
        if location:
            event_body["location"] = location
        if attendees:
            event_body["attendees"] = cls._parse_attendees(attendees)

        created = service.events().insert(
            calendarId=calendar_id, body=event_body
        ).execute()

        logger.info(f"Event created: {summary}, id={created.get('id')}")
        return json_response(data={
            "event_id": created.get("id"),
            "summary": summary,
            "htmlLink": created.get("htmlLink", ""),
        }, message="Event created successfully.")

    @classmethod
    def update_event(
        cls,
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
        Update an existing calendar event.

        Only non-empty fields will be updated; others remain unchanged.
        """
        service = cls._service()

        current = service.events().get(
            calendarId=calendar_id, eventId=event_id
        ).execute()

        if summary:
            current["summary"] = summary
        if start_time:
            current["start"] = {"dateTime": start_time}
        if end_time:
            current["end"] = {"dateTime": end_time}
        if description:
            current["description"] = description
        if location:
            current["location"] = location
        if attendees:
            current["attendees"] = cls._parse_attendees(attendees)

        updated = service.events().update(
            calendarId=calendar_id, eventId=event_id, body=current
        ).execute()

        logger.info(f"Event updated: {event_id}")
        return json_response(data={
            "event_id": updated.get("id"),
            "summary": updated.get("summary"),
            "htmlLink": updated.get("htmlLink", ""),
        }, message="Event updated successfully.")

    @classmethod
    def delete_event(
        cls,
        event_id: str,
        calendar_id: str = "primary",
    ) -> str:
        """Delete/cancel a calendar event."""
        service = cls._service()

        service.events().delete(
            calendarId=calendar_id, eventId=event_id
        ).execute()

        logger.info(f"Event deleted: {event_id}")
        return json_response(message=f"Event {event_id} deleted successfully.")
