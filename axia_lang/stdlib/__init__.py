"""Biblioteca padrão nativa da Axia v0.1 (host mínimo da linguagem).

Conectores de baixo nível expostos às primitivas `.ax`:
  - llm_driver   → llama-server (perfil RAM reduzida + Modo Soneca);
  - web_search   → busca web real + quarentena untrusted;
  - rede         → HTTP/JSON com proveniência obrigatória [untrusted] @ io.web;
  - portal_server→ compilador Portal + servidor HTTP roteando /api para .ax;
  - janela       → janela nativa WebView2 (pywebview) com fallback;
  - sistema      → RAM, versão, commit, config, tempo;
  - semver       → comparação de versões;
  - registro     → slots plugáveis (cortex/reasoner/memoria/codec/ferramentas).
"""

from __future__ import annotations

__all__ = [
    "llm_driver", "web_search", "rede", "portal_server", "janela",
    "sistema", "semver", "registro",
]
