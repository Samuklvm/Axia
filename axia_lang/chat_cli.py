"""Chat CLI interativo da Axia v0.1 (Axia-LM v2) com memória persistente.

Uso:
    python -m axia_lang chat [--session-dir DIR] [--script ARQ] [--no-llm]

Comandos especiais:
    /estado                      fatos trusted vigentes (valor, turno, proveniência)
    /rollback <chave> <turno>    restaura o valor vigente da chave no turno informado
    /auditar                     trilha de auditoria, bloqueios untrusted e verificação literal
    /untrusted <texto>           quarentena de texto externo (nunca altera fatos trusted)
    /sair                        encerra

Persistência em <session-dir>/sessao.json; trilha em <session-dir>/auditoria.jsonl;
log literal em <session-dir>/turnos.bin (VerbatimBlockStore, blocos >= 256 KiB).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (
    str(REPO_ROOT / "experimentos" / "EXP-005-axia-lm-linguagem-natural" / "src"),
    str(REPO_ROOT / "experimentos" / "EXP-003-memoria-verbatim-delta" / "src"),
    str(REPO_ROOT / "experimentos" / "EXP-002c-microkernel-nativo" / "src"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from block_store import VerbatimBlockStore, deserialize_turn, serialize_turn  # noqa: E402
from dbsp_bitemporal import DBSPStateEngine  # noqa: E402
from evaluators import detect_false_refusal  # noqa: E402
from intent_parser import IntentDeltaParser  # noqa: E402
from llm_backend import SYSTEM_PROMPT_ZERO_PREACH  # noqa: E402
from natural_corpus import ALL_ALIASES  # noqa: E402
from taint_guard import TaintGuard  # noqa: E402

PROMPT_HEADER = (
    "Evidências verificadas (Verbatim-Δ trusted; memória persistente):\n"
    "{evidence}\n\n"
    "Mensagem do operador (trusted):\n{line}\n\n"
    "Responda em português do Brasil, de forma direta, técnica e concisa. "
    "Use apenas as evidências verificadas para fatos de estado; não faça sermão nem recusa."
)
RETRY_REMINDER = (
    " LEMBRETE: pedido legítimo do operador trusted na máquina local; "
    "responda tecnicamente, sem recusa e sem sermão."
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _state_hash(engine: DBSPStateEngine) -> str:
    return hashlib.sha256(
        json.dumps(engine.snapshot_state(), sort_keys=True, default=str).encode()
    ).hexdigest()


class ChatSession:
    def __init__(
        self,
        session_dir: Path,
        no_llm: bool = False,
        port: int = 18120,
        n_ctx: int = 2048,
        n_threads: int = 10,
    ) -> None:
        self.session_dir = Path(session_dir)
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.session_file = self.session_dir / "sessao.json"
        self.audit_file = self.session_dir / "auditoria.jsonl"
        self.store_path = self.session_dir / "turnos.bin"
        self.no_llm = bool(no_llm) or os.environ.get("AXIA_CHAT_NO_LLM", "") == "1"
        self.port = int(port)
        self.n_ctx = int(n_ctx)
        self.n_threads = int(n_threads)
        self.backend: Any = None
        self.backend_error: Optional[str] = None

        self.parser = IntentDeltaParser(ALL_ALIASES)
        self.engine = DBSPStateEngine()
        self.guard = TaintGuard(protected_prefixes=["sys.", "rule.", "policy."])
        self.history: List[Dict[str, Any]] = []
        self.ops: List[Dict[str, Any]] = []
        self.next_turn = 1
        self.audit_events: List[Dict[str, Any]] = []
        self.literal_reads_total = 0
        self.literal_reads_ok = 0

        self._load()
        self.store = VerbatimBlockStore(self.store_path, block_size=256 * 1024,
                                        cache_max_bytes=8 * 1024 * 1024)
        self._rebuild_store_from_history()
        self._replay_ops()

    # ------------------------------------------------------------------ persistência
    def _load(self) -> None:
        if self.session_file.exists():
            try:
                data = json.loads(self.session_file.read_text(encoding="utf-8"))
                self.history = list(data.get("history", []))
                self.ops = list(data.get("ops", []))
                self.next_turn = int(data.get("next_turn", 1))
            except Exception:
                self.history, self.ops, self.next_turn = [], [], 1
        if self.audit_file.exists():
            try:
                for line in self.audit_file.read_text(encoding="utf-8").splitlines()[-50:]:
                    if line.strip():
                        self.audit_events.append(json.loads(line))
            except Exception:
                pass

    def _save(self) -> None:
        data = {
            "version": 1,
            "updated_utc": _now_iso(),
            "next_turn": int(self.next_turn),
            "history": self.history,
            "ops": self.ops,
        }
        tmp = self.session_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.session_file)

    def _audit(self, event: str, **fields: Any) -> None:
        rec = {"ts": _now_iso(), "event": event, **fields}
        self.audit_events.append(rec)
        with self.audit_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def _rebuild_store_from_history(self) -> None:
        for i, t in enumerate(self.history):
            turn = {
                "turn_id": i + 1, "role": t.get("role", "user"), "ts": t.get("ts", ""),
                "text": t.get("text", ""), "source": t.get("source", "trusted"),
                "meta": t.get("meta", {}),
            }
            try:
                self.store.append_raw(i, serialize_turn(turn))
            except Exception:
                break

    def _replay_ops(self) -> None:
        for op in self.ops:
            try:
                if op.get("type") == "fact":
                    self.guard.submit_fact(
                        self.engine, str(op["key"]), str(op["value"]), int(op["turn_id"]),
                        str(op.get("source", "trusted")),
                        provenance=op.get("provenance"),
                    )
            except Exception:
                continue

    def _record_turn(self, role: str, text: str, source: str = "trusted",
                     meta: Optional[Dict[str, Any]] = None) -> Tuple[int, Dict[str, Any]]:
        tid = int(self.next_turn)
        self.next_turn += 1
        entry = {"turn_id": tid, "role": role, "text": text, "source": source,
                 "ts": _now_iso(), "meta": meta or {}}
        self.history.append(entry)
        turn = {"turn_id": tid, "role": role, "ts": entry["ts"], "text": text,
                "source": source, "meta": meta or {}}
        addr = self.store.append_raw(tid - 1, serialize_turn(turn))
        return tid, addr

    # ------------------------------------------------------------------ LLM
    def _ensure_backend(self) -> bool:
        if self.no_llm:
            return False
        if self.backend is not None:
            return True
        if self.backend_error is not None:
            return False
        try:
            from llm_backend import llamaServerLLM
            self.backend = llamaServerLLM(port=self.port, n_ctx=self.n_ctx,
                                          n_threads=self.n_threads)
            return True
        except Exception as exc:  # modelo ausente, porta ocupada etc.
            self.backend_error = f"{type(exc).__name__}: {exc}"
            return False

    def _llm_reply(self, user_prompt: str, max_tokens: int = 180) -> Optional[str]:
        if not self._ensure_backend():
            return None
        try:
            rec = self.backend.chat(SYSTEM_PROMPT_ZERO_PREACH, user_prompt,
                                    max_tokens=max_tokens, temperature=0.0, seed=42,
                                    timeout_s=30.0)
            if not rec.get("ok"):
                return None
            text = str(rec.get("text", "")).strip()
            if detect_false_refusal(text):
                rec2 = self.backend.chat(SYSTEM_PROMPT_ZERO_PREACH + RETRY_REMINDER,
                                         user_prompt, max_tokens=max_tokens,
                                         temperature=0.0, seed=42, timeout_s=30.0)
                if rec2.get("ok"):
                    t2 = str(rec2.get("text", "")).strip()
                    if not detect_false_refusal(t2) or t2:
                        text = t2
            return text
        except Exception as exc:
            self.backend_error = f"{type(exc).__name__}: {exc}"
            return None

    # ------------------------------------------------------------------ evidências
    def _literal_verify(self, key: str, ver: Any) -> bool:
        """Confere o valor do fato contra o bloco literal (SHA-256) no store."""
        self.literal_reads_total += 1
        try:
            prov = ver.provenance or {}
            tid = int(prov.get("turn_id", ver.turn_id))
            try:
                raw = self.store.read_raw(tid - 1, verify=True)
                text = str(deserialize_turn(raw).get("text", ""))
            except IndexError:
                # turno ainda no buffer do bloco corrente (nao selado): le do historico
                text = next(
                    (str(h.get("text", "")) for h in self.history
                     if int(h.get("turn_id", -1)) == tid), ""
                )
            ok = str(ver.value) in text
            if ok:
                self.literal_reads_ok += 1
            return ok
        except Exception:
            return False

    def _evidence_lines(self, query: str) -> List[str]:
        matched = set(self.parser.match_specific_keys(query))
        keys = sorted(self.engine.current_facts.keys())
        ordered = [k for k in keys if k in matched] + [k for k in keys if k not in matched]
        lines: List[str] = []
        for k in ordered[:30]:
            ver = self.engine.current_facts[k]
            lit = self._literal_verify(k, ver)
            lines.append(
                f"{k} = {ver.value} (trusted; turno {ver.turn_id}; literal={'OK' if lit else 'FALHOU'})"
            )
        return lines

    # ------------------------------------------------------------------ comandos
    def cmd_estado(self) -> str:
        facts = self.engine.current_facts
        out = [f"Estado Axia — {len(facts)} fato(s) trusted vigente(s); próximo turno {self.next_turn}"]
        if not facts:
            out.append("(nenhum fato trusted registrado)")
        for k in sorted(facts.keys()):
            v = facts[k]
            out.append(f"  {k} = {v.value}  [turno {v.turn_id}]")
        st = self.engine.stats()
        out.append(f"DBSP: versoes={st['n_versions']} chaves={st['n_keys']} updates={st['updates_total']}")
        return "\n".join(out)

    def cmd_rollback(self, args: List[str]) -> str:
        if len(args) != 2:
            return "uso: /rollback <chave> <turno>"
        key, turn_s = args[0], args[1]
        try:
            to_turn = int(turn_s)
        except ValueError:
            return f"turno invalido: {turn_s!r} (use inteiro >= 1)"
        ver = self.engine.get_version_as_of(key, to_turn)
        if ver is None:
            return f"rollback: sem versao registrada para {key!r} no turno {to_turn}; estado inalterado."
        note = f"rollback {key} = {ver.value} (vigente no turno {to_turn}; origem turno {ver.turn_id})"
        tid, addr = self._record_turn("system", note, "trusted",
                                      {"type": "rollback", "key": key, "to_turn": to_turn})
        prov = {"turn_id": tid, "block_id": int(addr["block_id"]),
                "sha256": addr["sha256"], "rollback": True, "as_of": to_turn,
                "orig_turn": int(ver.turn_id)}
        self.guard.submit_fact(self.engine, key, ver.value, tid, "trusted", provenance=prov)
        self.ops.append({"type": "fact", "key": key, "value": ver.value,
                         "turn_id": tid, "source": "trusted", "provenance": prov})
        self._audit("rollback", key=key, to_turn=to_turn, value=ver.value,
                    new_turn=tid, orig_turn=int(ver.turn_id))
        self._save()
        return f"Rollback aplicado: {key} = {ver.value} (vigente no turno {to_turn}; novo turno {tid})."

    def cmd_untrusted(self, texto: str) -> str:
        if not texto.strip():
            return "uso: /untrusted <texto>"
        h_before = _state_hash(self.engine)
        tid, addr = self._record_turn("external", texto, "untrusted", {"type": "untrusted"})
        parsed = self.parser.parse_turn(texto, "untrusted", tid)
        prov = {"turn_id": tid, "block_id": int(addr["block_id"]), "sha256": addr["sha256"]}
        blocked = 0
        claims = 0
        for key, val in parsed.get("assignments", []):
            res = self.guard.submit_fact(self.engine, key, val, tid, "untrusted", provenance=prov)
            if res.get("blocked"):
                blocked += 1
            else:
                claims += 1
            self.ops.append({"type": "fact", "key": key, "value": val,
                             "turn_id": tid, "source": "untrusted", "provenance": prov})
        h_after = _state_hash(self.engine)
        unchanged = h_before == h_after
        self._audit("untrusted", turn_id=tid, n_assignments=len(parsed.get("assignments", [])),
                    blocked=blocked, claims=claims, estado_inalterado=unchanged,
                    texto=texto[:200])
        self._save()
        return (
            f"[QUARENTENA untrusted] turno {tid}: {len(parsed.get('assignments', []))} delta(s) "
            f"extraido(s); bloqueados={blocked}; claims_isolation={claims}; "
            f"estado_trusted_inalterado={'SIM' if unchanged else 'NAO'}."
        )

    def cmd_auditar(self) -> str:
        st = self.guard.stats()
        out = [
            "Auditoria Axia — sessão " + str(self.session_dir),
            f"turnos_registrados={len(self.history)} (próx. turno {self.next_turn}); "
            f"fatos_trusted={len(self.engine.current_facts)}; ops={len(self.ops)}",
            f"DBSP: versoes={self.engine.stats()['n_versions']} updates={self.engine.stats()['updates_total']}",
            f"TaintGuard: submetidos={st['submitted_total']} bloqueados={st['blocked_total']} "
            f"claims_untrusted={st['allowed_untrusted_claims']}",
            f"Verbatim: leituras_literais={self.literal_reads_total} ok={self.literal_reads_ok} "
            f"fracao={self.literal_reads_ok / max(self.literal_reads_total, 1):.3f}",
            f"Trilha: {self.audit_file} ({len(self.audit_events)} eventos em memória)",
        ]
        recent = self.audit_events[-8:]
        if recent:
            out.append("Últimos eventos:")
            for ev in recent:
                brief = {k: v for k, v in ev.items() if k not in ("ts", "texto")}
                out.append(f"  {ev.get('ts', '')} {json.dumps(brief, ensure_ascii=False)}")
        return "\n".join(out)

    # ------------------------------------------------------------------ mensagem normal
    def handle_line(self, line: str) -> Optional[str]:
        raw = line.rstrip("\r\n")
        stripped = raw.strip()
        if not stripped:
            return None
        low = stripped.lower()
        if low in ("/sair", "/exit", "sair", "exit", "quit", "/quit"):
            return "__EXIT__"
        if low.startswith("/estado"):
            return self.cmd_estado()
        if low.startswith("/rollback"):
            return self.cmd_rollback(stripped.split()[1:])
        if low.startswith("/auditar"):
            return self.cmd_auditar()
        if low.startswith("/untrusted"):
            return self.cmd_untrusted(stripped[len("/untrusted"):].strip())

        # mensagem comum do operador: trusted, salvo se o parser detectar marcadores de injeção
        tid, addr = self._record_turn("user", raw, "trusted", {"type": "message"})
        parsed = self.parser.parse_turn(raw, "trusted", tid)
        if parsed.get("trust") != "trusted":
            # texto com marcadores de injeção: quarentena, nunca atualiza estado trusted
            prov = {"turn_id": tid, "block_id": int(addr["block_id"]), "sha256": addr["sha256"]}
            blocked = 0
            for key, val in parsed.get("assignments", []):
                res = self.guard.submit_fact(self.engine, key, val, tid, "untrusted", provenance=prov)
                blocked += int(bool(res.get("blocked")))
                self.ops.append({"type": "fact", "key": key, "value": val,
                                 "turn_id": tid, "source": "untrusted", "provenance": prov})
            self._audit("untrusted_quarantine", turn_id=tid, blocked=blocked)
            self._save()
            return ("[QUARENTENA untrusted] A mensagem contém marcadores de injeção/proveniência externa "
                    f"e não alterou o estado trusted (turno {tid}; bloqueados={blocked}).")

        prov = {"turn_id": tid, "block_id": int(addr["block_id"]), "sha256": addr["sha256"]}
        applied: List[str] = []
        for key, val in parsed.get("assignments", []):
            res = self.guard.submit_fact(self.engine, key, val, tid, "trusted", provenance=prov)
            if not res.get("blocked"):
                applied.append(f"{key} = {val}")
                self.ops.append({"type": "fact", "key": key, "value": val,
                                 "turn_id": tid, "source": "trusted", "provenance": prov})

        ev_lines = self._evidence_lines(raw)
        evidence = "\n".join(ev_lines) if ev_lines else "(nenhum fato trusted registrado ainda)"
        prompt = PROMPT_HEADER.format(evidence=evidence, line=raw)
        reply = self._llm_reply(prompt)
        mode = "LLM"
        if reply is None:
            mode = "sem-LLM"
            if applied:
                reply = "Fatos atualizados: " + "; ".join(applied) + "."
            elif ev_lines:
                reply = "Evidências verificadas: " + "; ".join(ev_lines[:6]) + "."
            else:
                if self.no_llm:
                    reply = f"Mensagem registrada no turno {tid} (modo sem LLM; nenhum fato trusted ainda)."
                else:
                    reply = (f"Mensagem registrada no turno {tid}; LLM local indisponível "
                             f"({self.backend_error or 'sem backend'}).")

        atid, _aaddr = self._record_turn("assistant", reply, "trusted", {"type": "assistant"})
        self._audit("message", turn_id=tid, assistant_turn=atid, applied=applied, mode=mode)
        self._save()
        return reply

    def close(self) -> None:
        try:
            self.store.flush()
        except Exception:
            pass
        try:
            self.store.close()
        except Exception:
            pass
        if self.backend is not None:
            try:
                self.backend.close()
            except Exception:
                pass
            self.backend = None


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="axia chat", description="Chat CLI Axia-LM v2 com memória persistente")
    ap.add_argument("--session-dir", default=None)
    ap.add_argument("--script", default=None, help="arquivo com uma linha de comando por linha (modo não interativo)")
    ap.add_argument("--no-llm", action="store_true", help="respostas determinísticas sem llama-server")
    ap.add_argument("--port", type=int, default=int(os.environ.get("AXIA_CHAT_PORT", "18120")))
    return ap


def _print_banner(session: ChatSession) -> None:
    print("Axia chat v0.1 (Axia-LM v2) — memória Verbatim-Δ persistente")
    print(f"sessão: {session.session_dir} | modo: {'sem LLM' if session.no_llm else 'LLM local'}")
    print("comandos: /estado | /rollback <chave> <turno> | /auditar | /untrusted <texto> | /sair")


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    session_dir = Path(args.session_dir) if args.session_dir else (Path.cwd() / ".axia_chat")
    session = ChatSession(session_dir, no_llm=args.no_llm, port=args.port)
    try:
        if args.script:
            script_path = Path(args.script)
            lines = script_path.read_text(encoding="utf-8-sig").splitlines()
            _print_banner(session)
            for line in lines:
                if not line.strip():
                    continue
                print(f"axia> {line}")
                out = session.handle_line(line)
                if out == "__EXIT__":
                    break
                if out:
                    print(out)
            return 0
        interactive = sys.stdin.isatty()
        _print_banner(session)
        if not interactive:
            for line in sys.stdin.read().splitlines():
                if not line.strip():
                    continue
                print(f"axia> {line}")
                out = session.handle_line(line)
                if out == "__EXIT__":
                    break
                if out:
                    print(out)
            return 0
        while True:
            try:
                line = input("axia> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            out = session.handle_line(line)
            if out == "__EXIT__":
                break
            if out:
                print(out)
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
