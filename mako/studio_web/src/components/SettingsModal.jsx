/**
 * Adapted from Open-claude (`src/components/SettingsModal.jsx`, MIT License)
 * fused with LibreChat settings navigation and wired 100% to Mako's real backend:
 *  - General (Profile, Instructions, Theme dark/light/system)
 *  - Models & Hardware (Real local brains/engines, RAM UMA budget 256..1536 MiB, Sleep/Wake)
 *  - Memory Verbatim-Δ (Live DBSP facts from `/api/state` + add fact via `/api/save_memory`)
 *  - Updates (In-app 1-click check & apply via `/api/update/check` + `/api/update/apply`)
 *  - Privacy (Export & Clear via `/api/privacy/*`)
 *  - About Mako Studio (official Mako icon + open-source attribution)
 */
import { useEffect, useState } from 'react';
import {
  User,
  Cpu,
  Database,
  DownloadCloud,
  Shield,
  Info,
  Check,
  RefreshCw,
  Moon,
  Sun,
  Trash2,
} from 'lucide-react';
import { Dialog } from './Dialog';
import { useChat } from '../context/ChatContext';
import { useTheme } from '../context/ThemeContext';
import {
  applyMakoUpdate,
  checkMakoUpdate,
  clearMakoPrivacy,
  exportMakoPrivacy,
  fetchMakoState,
  saveMakoMemory,
} from '@/services/makoAdapter/workspace';

const TABS = [
  { id: 'general', label: 'Geral & Aparência', icon: User },
  { id: 'models', label: 'Modelos & RAM', icon: Cpu },
  { id: 'memory', label: 'Memória DBSP', icon: Database },
  { id: 'updates', label: 'Atualizações', icon: DownloadCloud },
  { id: 'privacy', label: 'Dados & Privacidade', icon: Shield },
  { id: 'about', label: 'Sobre o Mako', icon: Info },
];

export function SettingsModal({ isOpen, onClose }) {
  const {
    userName,
    setUserName,
    customSystemPrompt,
    setCustomSystemPrompt,
    makoModels,
    selectedModelId,
    selectMakoModel,
    ramBudgetMib,
    setRamBudgetMib,
    backendStatus,
    toggleSleep,
    refreshBackend,
    deleteAllChats,
  } = useChat();
  const { theme, setTheme } = useTheme();

  const [tab, setTab] = useState('general');
  const [nameDraft, setNameDraft] = useState(userName);
  const [promptDraft, setPromptDraft] = useState(customSystemPrompt);
  const [notice, setNotice] = useState('');

  // Memory DBSP
  const [facts, setFacts] = useState([]);
  const [memKey, setMemKey] = useState('');
  const [memVal, setMemVal] = useState('');

  // Updates
  const [updateInfo, setUpdateInfo] = useState(null);
  const [checkingUpd, setCheckingUpd] = useState(false);
  const [applyingUpd, setApplyingUpd] = useState(false);

  // Privacy confirmation
  const [confirmClear, setConfirmClear] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    setNameDraft(userName);
    setPromptDraft(customSystemPrompt);
    setNotice('');
    setConfirmClear(false);
  }, [isOpen, userName, customSystemPrompt]);

  useEffect(() => {
    if (!isOpen || tab !== 'memory') return;
    fetchMakoState()
      .then((res) => {
        const cur = res?.current_facts || res?.facts || {};
        if (Array.isArray(cur)) {
          setFacts(cur);
        } else if (cur && typeof cur === 'object') {
          setFacts(Object.entries(cur).map(([k, v]) => ({ chave: k, valor: String(v) })));
        }
      })
      .catch(() => {});
  }, [isOpen, tab]);

  const handleSaveGeneral = async () => {
    await setUserName(nameDraft.trim());
    await setCustomSystemPrompt(promptDraft);
    setNotice('Preferências salvas no backend do Mako.');
  };

  const handleAddFact = async (e) => {
    e.preventDefault();
    if (!memKey.trim() || !memVal.trim()) return;
    try {
      await saveMakoMemory(memKey.trim(), memVal.trim());
      setFacts((prev) => [{ chave: memKey.trim(), valor: memVal.trim() }, ...prev]);
      setMemKey('');
      setMemVal('');
      setNotice('Fato salvo na memória Verbatim-Δ.');
    } catch (err) {
      setNotice(`Erro ao salvar fato: ${err.message}`);
    }
  };

  const handleCheckUpdate = async () => {
    setCheckingUpd(true);
    setNotice('');
    try {
      const info = await checkMakoUpdate();
      setUpdateInfo(info);
    } catch (err) {
      setNotice(`Erro ao verificar atualizações: ${err.message}`);
    } finally {
      setCheckingUpd(false);
    }
  };

  const handleApplyUpdate = async () => {
    setApplyingUpd(true);
    setNotice('');
    try {
      const res = await applyMakoUpdate();
      setNotice(res?.mensagem || 'Atualização processada.');
    } catch (err) {
      setNotice(`Erro ao aplicar atualização: ${err.message}`);
    } finally {
      setApplyingUpd(false);
    }
  };

  const handleExportPrivacy = async () => {
    try {
      const res = await exportMakoPrivacy();
      setNotice(res?.mensagem || 'Exportação concluída.');
    } catch (err) {
      setNotice(`Erro ao exportar: ${err.message}`);
    }
  };

  const handleClearPrivacy = async () => {
    try {
      await clearMakoPrivacy();
      deleteAllChats();
      setConfirmClear(false);
      setNotice('Histórico local e memória Verbatim-Δ limpos.');
    } catch (err) {
      setNotice(`Erro ao limpar dados: ${err.message}`);
    }
  };

  const isSleeping = Boolean(backendStatus?.sleeping || backendStatus?.llm?.sleeping);

  return (
    <Dialog open={isOpen} onClose={onClose} title="Configurações do Mako Studio">
      <div className="settings-layout">
        <nav className="settings-nav" aria-label="Seções de configuração">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              className={tab === t.id ? 'is-active' : ''}
              onClick={() => {
                setTab(t.id);
                setNotice('');
              }}
            >
              <t.icon size={16} />
              <span>{t.label}</span>
            </button>
          ))}
        </nav>

        <div className="settings-content">
          {notice && <div className="settings-notice">{notice}</div>}

          {tab === 'general' && (
            <>
              <h3>Geral & Aparência</h3>
              <div className="settings-field">
                <label htmlFor="mako-user-name">Seu nome</label>
                <input
                  id="mako-user-name"
                  value={nameDraft}
                  onChange={(e) => setNameDraft(e.target.value)}
                  placeholder="Como o Mako deve chamar você"
                />
              </div>

              <div className="settings-field">
                <label htmlFor="mako-custom-instr">Instruções padrão do sistema</label>
                <textarea
                  id="mako-custom-instr"
                  value={promptDraft}
                  onChange={(e) => setPromptDraft(e.target.value)}
                  placeholder="Preferências de tom, idioma ou formato de código…"
                />
              </div>

              <div className="mb-5">
                <button type="button" className="primary-button" onClick={handleSaveGeneral}>
                  Salvar preferências
                </button>
              </div>

              <div className="settings-row">
                <div>
                  <strong>Tema da interface</strong>
                  <p>Paleta oficial derivada do ícone do Mako Studio (escuro por padrão).</p>
                  <div className="theme-options">
                    {[
                      { id: 'dark', label: 'Escuro', preview: 'preview-dark' },
                      { id: 'light', label: 'Claro', preview: '' },
                      { id: 'system', label: 'Sistema', preview: 'preview-system' },
                    ].map((opt) => (
                      <button
                        key={opt.id}
                        type="button"
                        className={`theme-option ${theme === opt.id ? 'is-selected' : ''}`}
                        onClick={() => setTheme(opt.id)}
                      >
                        <span className={`theme-preview ${opt.preview}`}>
                          <i />
                          <i />
                        </span>
                        <span>
                          {opt.label}
                          {theme === opt.id && <Check size={13} className="text-[var(--accent)]" />}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </>
          )}

          {tab === 'models' && (
            <>
              <h3>Modelos Locais & Orçamento de RAM UMA</h3>
              <div className="settings-field">
                <label>Motor / Cérebro ativo</label>
                <div className="flex flex-col gap-2">
                  {makoModels.map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => selectMakoModel(m.id)}
                      className={`text-left p-3 rounded-lg border flex items-center justify-between transition ${
                        selectedModelId === m.id
                          ? 'border-[var(--accent)] bg-[var(--accent-navy)]/50'
                          : 'border-[var(--border)] bg-[var(--bg-primary)] hover:border-[var(--border-light)]'
                      }`}
                    >
                      <div>
                        <div className="text-sm font-medium">{m.name}</div>
                        <div className="text-xs text-[var(--text-secondary)]">
                          {m.provider} · {m.description}
                        </div>
                      </div>
                      {selectedModelId === m.id && (
                        <Check size={16} className="text-[var(--accent)] shrink-0" />
                      )}
                    </button>
                  ))}
                </div>
              </div>

              <div className="settings-field">
                <div className="flex items-center justify-between mb-1">
                  <label htmlFor="mako-ram-slider" className="mb-0">
                    Orçamento de RAM UMA do Core
                  </label>
                  <span id="lblRam" className="text-xs font-mono text-[var(--accent)]">
                    {ramBudgetMib} MiB
                  </span>
                </div>
                <input
                  id="mako-ram-slider"
                  type="range"
                  min={256}
                  max={1536}
                  step={64}
                  value={ramBudgetMib}
                  onChange={(e) => setRamBudgetMib(Number(e.target.value))}
                />
                <p>
                  Teto de segurança para inferência Mako (até 1.536 MiB = 1,50 GiB). Uso atual:{' '}
                  <strong>
                    {backendStatus?.ram?.total_mb
                      ? `${Math.round(backendStatus.ram.total_mb)} MiB`
                      : '—'}
                  </strong>
                </p>
              </div>

              <div className="settings-row">
                <div>
                  <strong>Hibernação do LLM Local</strong>
                  <p>
                    Estado atual: <strong>{isSleeping ? 'Dormindo (RAM liberada)' : 'Acordado'}</strong>
                  </p>
                </div>
                <button type="button" className="secondary-button" onClick={toggleSleep}>
                  {isSleeping ? <Sun size={15} /> : <Moon size={15} />}
                  {isSleeping ? 'Acordar LLM' : 'Colocar em soneca'}
                </button>
              </div>
            </>
          )}

          {tab === 'memory' && (
            <>
              <h3>Memória Verbatim-Δ / DBSP</h3>
              <form onSubmit={handleAddFact} className="flex flex-col sm:flex-row gap-2 mb-4">
                <input
                  value={memKey}
                  onChange={(e) => setMemKey(e.target.value)}
                  placeholder="Chave (ex.: nota.preferencia)"
                  className="flex-1"
                />
                <input
                  value={memVal}
                  onChange={(e) => setMemVal(e.target.value)}
                  placeholder="Valor"
                  className="flex-1"
                />
                <button type="submit" className="primary-button">
                  Salvar
                </button>
              </form>
              <div className="flex flex-col gap-2 max-h-60 overflow-y-auto">
                {facts.length === 0 ? (
                  <p className="text-xs text-[var(--text-tertiary)]">
                    Nenhum fato registrado na memória DBSP ainda.
                  </p>
                ) : (
                  facts.map((f, idx) => (
                    <div
                      key={idx}
                      className="p-2.5 rounded-lg bg-[var(--bg-primary)] border border-[var(--border)] text-xs flex justify-between gap-3"
                    >
                      <code className="text-[var(--accent)]">{f.chave || f.key}</code>
                      <span className="text-[var(--text-secondary)] truncate">
                        {f.valor || f.value}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </>
          )}

          {tab === 'updates' && (
            <>
              <h3>Atualizações do Mako Studio</h3>
              <p className="text-xs text-[var(--text-secondary)] mb-4">
                Verifique e aplique atualizações oficiais assinadas por SHA-256 diretamente pela
                interface, sem precisar baixar manualmente do GitHub.
              </p>
              <div className="flex flex-wrap gap-2 mb-4">
                <button
                  type="button"
                  className="secondary-button"
                  onClick={handleCheckUpdate}
                  disabled={checkingUpd}
                >
                  <RefreshCw size={14} className={checkingUpd ? 'animate-spin' : ''} />
                  {checkingUpd ? 'Verificando…' : 'Verificar atualizações'}
                </button>
                {updateInfo?.nova && (
                  <button
                    type="button"
                    className="primary-button"
                    onClick={handleApplyUpdate}
                    disabled={applyingUpd}
                  >
                    <DownloadCloud size={14} />
                    {applyingUpd ? 'Aplicando…' : 'Atualizar agora (1 clique)'}
                  </button>
                )}
              </div>
              {updateInfo && (
                <div className="p-3 rounded-lg bg-[var(--bg-primary)] border border-[var(--border)] text-xs">
                  <div>
                    <strong>Status:</strong> {updateInfo.status || (updateInfo.nova ? 'Nova versão disponível' : 'Atualizado')}
                  </div>
                  {updateInfo.versao_atual && (
                    <div className="mt-1">
                      <strong>Versão local:</strong> {updateInfo.versao_atual}
                    </div>
                  )}
                  {updateInfo.versao_remota && (
                    <div className="mt-1">
                      <strong>Última release:</strong> {updateInfo.versao_remota}
                    </div>
                  )}
                </div>
              )}
            </>
          )}

          {tab === 'privacy' && (
            <>
              <h3>Dados & Privacidade</h3>
              <div className="settings-row">
                <div>
                  <strong>Exportar dados locais</strong>
                  <p>Gera cópia dos registros locais do Mako Studio.</p>
                </div>
                <button type="button" className="secondary-button" onClick={handleExportPrivacy}>
                  Exportar
                </button>
              </div>
              <div className="settings-row">
                <div>
                  <strong>Limpar conversas e memória local</strong>
                  <p>Remove conversas salvas e limpa a memória Verbatim-Δ.</p>
                </div>
                {!confirmClear ? (
                  <button
                    type="button"
                    className="danger-button"
                    onClick={() => setConfirmClear(true)}
                  >
                    <Trash2 size={14} />
                    Limpar tudo
                  </button>
                ) : (
                  <div className="flex gap-2">
                    <button
                      type="button"
                      className="secondary-button"
                      onClick={() => setConfirmClear(false)}
                    >
                      Cancelar
                    </button>
                    <button type="button" className="danger-button" onClick={handleClearPrivacy}>
                      Confirmar limpeza
                    </button>
                  </div>
                )}
              </div>
            </>
          )}

          {tab === 'about' && (
            <div className="about-settings">
              <img src="/mako-icon.png" alt="Mako Studio" />
              <h4>Mako Studio</h4>
              <p>
                Interface oficial da plataforma <strong>Axia / Mako</strong>, construída por fusão
                real de código-fonte dos projetos open-source <strong>Open-claude</strong>,{' '}
                <strong>LibreChat</strong>, <strong>Open Artifacts</strong> e{' '}
                <strong>E2B Fragments</strong>, integrada diretamente ao motor local Axia/Mako,
                exploração do Chrome e Modo de Estudos.
              </p>
              <p>
                Consulte <code>docs/PROVENANCE_MERGE_MAP.md</code> e{' '}
                <code>THIRD_PARTY_LICENSES.md</code> para rastreabilidade completa e licenças MIT /
                Apache-2.0.
              </p>
            </div>
          )}
        </div>
      </div>

      <footer className="settings-footer">
        <span>Mako Studio · Axia Core Local</span>
        <button
          type="button"
          className="secondary-button"
          onClick={() => {
            refreshBackend();
            onClose();
          }}
        >
          Fechar
        </button>
      </footer>
    </Dialog>
  );
}
