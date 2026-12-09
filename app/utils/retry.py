from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


def retry_delay(headers, attempt: int) -> float:
    header = headers.get("Retry-After") if headers else None
    if header:
        try:
            return max(0, float(header))
        except ValueError:
            try:
                return max(0, (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds())
            except (ValueError, TypeError):
                pass
    return 0.5 * 2**attempt
