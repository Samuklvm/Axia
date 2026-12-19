"""Aria: interface e runtime de sistema sobre a linguagem Axia.

Módulos principais:
  - llm_runtime: llama-server com perfil de RAM reduzida e Modo Soneca;
  - web_search: busca web real com quarentena untrusted;
  - web_ui: servidor local da Aria Studio (UI escrita em Axia/Portal).
"""

__all__ = ["llm_runtime", "web_search", "web_ui"]
__version__ = "0.2.0-alpha"
