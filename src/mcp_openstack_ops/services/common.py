"""
Shared helpers for get-by-id/list service functions.

Covers the cross-cutting conventions used by the admin-scoped debugging
tools: dual UTC/ICT timestamps, distinguishing not_found from
forbidden_or_scope errors, and project ID -> name resolution.
"""

import logging
from datetime import datetime, timezone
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
        dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    else:
        try:
            dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            return None

    return {
        'utc': dt.astimezone(timezone.utc).isoformat(),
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


def resolve_project_name(conn, project_id: str | None, cache: dict[str, str] | None = None) -> str:
    """
    Resolve a project ID to its name.

    Pass a shared dict as `cache` when resolving names for many resources
    in one call (e.g. list_ports) to avoid one Keystone lookup per item.
    """
    if not project_id:
        return 'N/A'
    if cache is not None and project_id in cache:
        return cache[project_id]

    try:
        name = conn.identity.get_project(project_id).name
    except Exception as e:
        logger.debug(f"Could not resolve project name for {project_id}: {e}")
        name = 'N/A'

    if cache is not None:
        cache[project_id] = name
    return name
