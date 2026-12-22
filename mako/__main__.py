"""CLI oficial do Mako Studio (`mako app`, `mako chrome-info`, `mako modules`, `mako update`)."""
from __future__ import annotations

import json
import sys
from typing import List, Optional


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in ("chrome-info", "chrome-setup"):
        from axia_research.browser_agent import build_mako_chrome_launch_command
        print(json.dumps(build_mako_chrome_launch_command(), indent=2, ensure_ascii=False))
        return 0
    # Delega para o entry point desktop/módulos/update compilado em .ax
    from aria.__main__ import main as _studio_main
    return _studio_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
