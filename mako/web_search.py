"""Compatibilidade: conector web/quarentena movido para axia_lang.stdlib.web_search."""
from axia_lang.stdlib import web_search as _impl
from axia_lang.stdlib.web_search import *  # noqa: F401,F403
from axia_lang.stdlib.web_search import _ATTACK_TARGET_RE, SYSTEM_PROMPT_WEB_UNTRUSTED  # noqa: F401
__all__ = _impl.__all__


def __getattr__(name):
    return getattr(_impl, name)
