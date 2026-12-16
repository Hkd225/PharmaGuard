"""Document versioning — master §A.

Version strings match `DocumentVersion.version` (^v\\d+(\\.\\d+)*$).
A new upload always gets a NEW version; stored versions never mutate (master §8).
"""

from __future__ import annotations

import re
from typing import List, Optional

from ...domain.ids import version_sort_key

_VERSION_RE = re.compile(r"^v\d+(\.\d+)*$")


def next_version(current: Optional[str]) -> str:
    """Bump the last numeric segment of the current GMP version string.

    Examples: None -> 'v1.0'; 'v1.0' -> 'v1.1'; 'v2' -> 'v3'; 'v1.10' -> 'v1.11'.
    Raises ValueError for invalid version strings (master §A).
    """
    if current is None or current == "":
        return "v1.0"
    if not _VERSION_RE.match(current):
        raise ValueError(f"Invalid GMP version string: {current!r}")
    parts = current[1:].split(".")
    parts[-1] = str(int(parts[-1]) + 1)
    return "v" + ".".join(parts)


def latest_version_string(versions: Optional[List[str]]) -> Optional[str]:
    """Latest version string by numeric sort (master §A)."""
    if not versions:
        return None
    return max(versions, key=version_sort_key)
