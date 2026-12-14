"""Group definitions (M6, docs/03 §2.1).

Pure model — no HA imports. Entry options hold ``groups{ id: {name} }``;
membership lives on the device subentry (``group_id``), so a group can be
deleted without bricking records: a dangling ``group_id`` simply projects
as "no group". Ids are generated (never name-derived), matching the
stable-identity principle used by subentries and alert rules.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from .const import (
    GROUP_ID_PATTERN,
    GROUP_NAME_KEY,
    GROUP_NAME_MAX_CHARS,
    MAX_GROUPS,
)
from .records import RecordError

GROUP_ID_RE = re.compile(GROUP_ID_PATTERN)


def validate_groups(raw: Any) -> dict[str, dict[str, Any]]:
    """Validate the entry-options ``groups`` mapping (contain-the-key).

    ``None`` → ``{}``. Every id must match the group-id pattern, every name
    must be a non-empty bounded string; unknown keys and count overflow are
    rejected. Order is preserved (dict insertion order) so the options UI
    can show a stable list.
    """
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise RecordError("base", "invalid_groups")
    if len(raw) > MAX_GROUPS:
        raise RecordError("base", "invalid_groups")
    groups: dict[str, dict[str, Any]] = {}
    for raw_id, raw_group in raw.items():
        if not isinstance(raw_id, str) or not GROUP_ID_RE.fullmatch(raw_id):
            raise RecordError("base", "invalid_groups")
        if not isinstance(raw_group, Mapping):
            raise RecordError("base", "invalid_groups")
        unknown = set(raw_group) - {GROUP_NAME_KEY}
        if unknown:
            raise RecordError("base", "unexpected_key")
        name = raw_group.get(GROUP_NAME_KEY)
        if not isinstance(name, str):
            raise RecordError("base", "invalid_groups")
        name = name.strip()
        if not name or len(name) > GROUP_NAME_MAX_CHARS:
            raise RecordError("base", "invalid_groups")
        groups[raw_id] = {GROUP_NAME_KEY: name}
    return groups


def group_name_for(groups: Mapping[str, Mapping[str, Any]], group_id: Any) -> str | None:
    """Resolve a subentry's group_id to its display name; None when dangling."""
    if not isinstance(group_id, str) or not group_id:
        return None
    group = groups.get(group_id)
    if not isinstance(group, Mapping):
        return None
    name = group.get(GROUP_NAME_KEY)
    return name if isinstance(name, str) and name else None