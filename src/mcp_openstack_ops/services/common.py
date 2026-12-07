"""
Shared helpers for the Magnum and CAPI service functions.

Dual UTC/ICT timestamps, and telling a missing resource (not_found) apart
from a permission or scope problem (forbidden_or_scope).
"""

import logging
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from openstack import exceptions as os_exceptions

logger = logging.getLogger(__name__)

ICT = ZoneInfo("Asia/Ho_Chi_Minh")


def dual_timestamp(value: Any) -> dict[str, str] | None:
    """
    Return {'utc': ..., 'ict': ...} ISO 8601 timestamps for a datetime or an
    ISO-formatted string. Naive values are treated as UTC (that's what the
    OpenStack APIs return).

    Returns None for a missing/None/unparseable value, so an absent
    timestamp (e.g. an unfinished action's finish_time) stays absent
    instead of being reported as the current time.
    """
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=UTC)
    else:
        try:
            dt = datetime.fromisoformat(str(value))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
        except (ValueError, TypeError):
            return None

    return {
        'utc': dt.astimezone(UTC).isoformat(),
        'ict': dt.astimezone(ICT).isoformat(),
    }


def classify_openstack_error(exc: Exception) -> str:
    """
    Classify an OpenStack SDK exception for callers that need to tell a
    genuinely-missing resource apart from a permission/scope problem,
    instead of collapsing both into a generic "not found".

    Returns 'not_found', 'forbidden_or_scope', or 'error'.
    """
    if isinstance(exc, os_exceptions.ForbiddenException):
        return 'forbidden_or_scope'
    if isinstance(exc, os_exceptions.NotFoundException):
        return 'not_found'

    status_code = getattr(exc, 'status_code', None)
    if status_code is None:
        # Raw requests errors (raise_for_status) keep the code on .response
        status_code = getattr(getattr(exc, 'response', None), 'status_code', None)
    if status_code == 404:
        return 'not_found'
    if status_code in (401, 403):
        return 'forbidden_or_scope'
    return 'error'
