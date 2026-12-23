"""Compatibilidade: driver llama-server movido para axia_lang.stdlib.llm_driver."""
from axia_lang.stdlib import llm_driver as _impl
from axia_lang.stdlib.llm_driver import *  # noqa: F401,F403
__all__ = _impl.__all__


def __getattr__(name):
    return getattr(_impl, name)
