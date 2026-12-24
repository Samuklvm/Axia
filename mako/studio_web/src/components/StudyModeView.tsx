import { useEffect, useState } from 'react';
import { BookOpen, FlaskConical, Play, Search, RefreshCw, FileText } from 'lucide-react';
import {
  fetchStudyStatus,
  queryStudyKnowledge,
  startStudyMission,
} from '@/services/makoAdapter/workspace';

/**
 * Study Mode & Research Lab view (retained per user instruction alongside the 4 merged upstreams).
 * Wired 100% to `/api/research/status`, `/api/lab/start`, `/api/knowledge/dossiers`,
 * `/api/knowledge/playbooks`, and `/api/knowledge/query`.
 */
export function StudyModeView({ onSendToChat }: { onSendToChat: (prompt: string) => void }) {
  const [data, setData] = useState<{ research: any; dossiers: any[]; playbooks: any[] }>({
    research: null,
    dossiers: [],
    playbooks: [],
  });
  const [loading, setLoading] = useState(true);
  const [missionCmd, setMissionCmd] = useState('');
  const [runningMission, setRunningMission] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [feedback, setFeedback] = useState('');

  const loadStudy = async () => {
    setLoading(true);
    try {
      const res = await fetchStudyStatus();
      setData(res);
    } catch (e: any) {
      setFeedback(`Erro ao carregar Modo de Estudos: ${e.message}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStudy();
  }, []);

  const handleStartMission = async (e: React.FormEvent) => {
    e.preventDefault();
    const cmd = missionCmd.trim();
    if (!cmd) return;
    setRunningMission(true);
    setFeedback('');
    try {
      const res = await startStudyMission(cmd, 3);
      setFeedback(
        res?.summary ||
          res?.mensagem ||
          `Missão de estudo iniciada (${res?.mission_id || 'Mako Lab'}).`,
      );
      setMissionCmd('');
      await loadStudy();
    } catch (err: any) {
      setFeedback(`Falha ao iniciar missão: ${err.message}`);
    } finally {
      setRunningMission(false);
    }
  };

  const handleQueryKnowledge = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    try {
      const res = await queryStudyKnowledge(searchQuery.trim(), 8);
      setSearchResults(Array.isArray(res?.results) ? res.results : []);
    } catch (err: any) {
      setFeedback(`Erro na consulta: ${err.message}`);
    }
  };

  return (
    <div className="library-scroller">
      <section className="chat-library">
        <header>
          <h1 className="flex items-center gap-3">
            <BookOpen className="text-[var(--accent)]" size={28} />
            Modo de Estudos & Mako Lab
          </h1>
          <button type="button" className="secondary-button" onClick={loadStudy} disabled={loading}>
            <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
            Atualizar
          </button>
        </header>
        <p className="library-description">
          Pesquisa cronometrada sem limites de raciocínio, verificação cruzada de fontes, dossiês e
          playbooks persistidos no Knowledge Store do Mako.
        </p>

        {feedback && <div className="settings-notice">{feedback}</div>}

        <div className="mako-feature-grid">
          <div className="mako-card">
            <h3>
              <FlaskConical size={17} className="text-[var(--accent)]" />
              Iniciar Missão de Estudo (Mako Lab)
            </h3>
            <p>
              Defina um tema ou objetivo de pesquisa. O Mako executa investigação estruturada e
              salva achados verificados no diário.
            </p>
            <form onSubmit={handleStartMission} className="flex flex-col gap-2">
              <input
                value={missionCmd}
                onChange={(e) => setMissionCmd(e.target.value)}
                placeholder="Ex.: Estude otimização de kernels AVX2 e compressão sem perdas"
                className="px-3 py-2 text-xs rounded-lg bg-[var(--bg-primary)] border border-[var(--border-light)] text-[var(--text-primary)]"
              />
              <div className="flex gap-2">
                <button
                  type="submit"
                  className="primary-button"
                  disabled={runningMission || !missionCmd.trim()}
                >
                  <Play size={14} />
                  {runningMission ? 'Pesquisando…' : 'Executar missão'}
                </button>
                <button
                  type="button"
                  className="secondary-button"
                  onClick={() =>
                    onSendToChat(
                      `/deep-research ${missionCmd.trim() || 'Crie um guia completo de estudo com fontes e exercícios'}`,
                    )
                  }
                >
                  Abrir no Chat (/deep-research)
                </button>
              </div>
            </form>
          </div>

          <div className="mako-card">
            <h3>
              <Search size={17} className="text-[var(--accent)]" />
              Consultar Base de Conhecimento
            </h3>
            <p>
              Dossiês: <strong>{data.dossiers.length}</strong> · Playbooks:{' '}
              <strong>{data.playbooks.length}</strong> · Regras de excelência:{' '}
              <strong>{data.research?.excelencia_rules_count ?? 0}</strong>
            </p>
            <form onSubmit={handleQueryKnowledge} className="flex gap-2">
              <input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Buscar nos dossiês e playbooks…"
                className="flex-1 px-3 py-2 text-xs rounded-lg bg-[var(--bg-primary)] border border-[var(--border-light)] text-[var(--text-primary)]"
              />
              <button type="submit" className="secondary-button">
                Buscar
              </button>
            </form>
            {searchResults.length > 0 && (
              <div className="mt-3 flex flex-col gap-1.5 max-h-40 overflow-y-auto">
                {searchResults.map((item, idx) => (
                  <div
                    key={idx}
                    className="p-2 rounded-lg bg-[var(--bg-primary)] border border-[var(--border)] text-xs"
                  >
                    <div className="font-medium text-[var(--text-primary)]">
                      {item.title || item.key || `Resultado #${idx + 1}`}
                    </div>
                    {item.snippet && (
                      <div className="text-[var(--text-secondary)] mt-0.5 line-clamp-2">
                        {item.snippet}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="mako-card">
          <h3 className="mb-3">
            <FileText size={16} className="text-[var(--accent)]" />
            Dossiês e Playbooks Salvos
          </h3>
          {data.dossiers.length === 0 && data.playbooks.length === 0 ? (
            <p className="text-xs text-[var(--text-tertiary)] m-0">
              Nenhum dossiê salvo ainda. Inicie uma missão de estudo acima ou use{' '}
              <code>/deep-research</code> no chat.
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {data.dossiers.map((d, idx) => (
                <button
                  key={`dos-${idx}`}
                  type="button"
                  onClick={() =>
                    onSendToChat(`Revise e aprofunde o dossiê "${d.title || d.topic || 'Pesquisa'}"`)
                  }
                  className="text-left p-3 rounded-lg bg-[var(--bg-primary)] border border-[var(--border)] hover:border-[var(--accent)] transition"
                >
                  <div className="text-xs font-semibold text-[var(--text-primary)] truncate">
                    {d.title || d.topic || 'Dossiê'}
                  </div>
                  <div className="text-[11px] text-[var(--text-tertiary)] mt-1 line-clamp-2">
                    {d.summary || d.topic || 'Dossiê de pesquisa Mako'}
                  </div>
                </button>
              ))}
              {data.playbooks.map((p, idx) => (
                <button
                  key={`pb-${idx}`}
                  type="button"
                  onClick={() =>
                    onSendToChat(`Aplique o playbook "${p.title || p.name}" na nossa tarefa atual`)
                  }
                  className="text-left p-3 rounded-lg bg-[var(--bg-primary)] border border-[var(--border)] hover:border-[var(--accent)] transition"
                >
                  <div className="text-xs font-semibold text-[var(--accent)] truncate">
                    Playbook · {p.title || p.name}
                  </div>
                  <div className="text-[11px] text-[var(--text-tertiary)] mt-1">
                    Domínio: {p.domain || 'geral'}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
