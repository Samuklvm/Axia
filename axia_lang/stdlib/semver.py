"""SemVer mínimo para o verificador de updates em .ax."""

from __future__ import annotations

import re
from typing import Tuple


def parse_semver(text: str) -> Tuple[int, int, int]:
    s = str(text or "").strip().lstrip("vV")
    m = re.match(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", s)
    if not m:
        return (0, 0, 0)
    return (
        int(m.group(1) or 0),
        int(m.group(2) or 0),
        int(m.group(3) or 0),
    )


def eh_mais_nova(atual: str, remota: str) -> bool:
    """True se `remota` for estritamente mais nova que `atual`."""
    return parse_semver(remota) > parse_semver(atual)


__all__ = ["parse_semver", "eh_mais_nova"]
