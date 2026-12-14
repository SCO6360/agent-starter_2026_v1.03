from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic_ai import ModelRetry


def get_current_time(timezone: str = "UTC") -> str:
    """Get the current date and time.

    Args:
        timezone: An IANA time zone name, such as "UTC", "America/Toronto" or "Europe/Paris".
    """
    try:
        tz = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ModelRetry(
            f"Unknown time zone {timezone!r}. Use an IANA name like 'Europe/Paris'."
        ) from exc
    return datetime.now(tz).strftime("%A %Y-%m-%d %H:%M:%S %Z")
