import { useEffect, useState } from 'react';
import { Chrome, Play, Pause, Link2, RefreshCw, ExternalLink, CheckCircle2, AlertCircle } from 'lucide-react';
import {
  connectChromeOneClick,
  createChromeShortcut,
  fetchChromeStatus,
  toggleChromePause,
} from '@/services/makoAdapter/workspace';

/**
 * Chrome Exploration view (retained per user instruction alongside the 4 merged upstreams).
 * Wired 100% to `/api/chrome/status`, `/api/chrome/connect`, `/api/chrome/pause`, `/api/chrome/shortcut`.
 */
export function ChromeExploreView({ onSendToChat }: { onSendToChat: (prompt: string) => void }) {
  const [status, setStatus] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState('');
  const [targetUrl, setTargetUrl] = useState('https://www.google.com');
  const [feedback, setFeedback] = useState('');

  const loadStatus = async () => {
    setLoading(true);
    try {
      const res = await fetchChromeStatus();
      setStatus(res);
    } catch (e: any) {
      setFeedback(`Não foi possível consultar o Chrome Companion: ${e.message}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const handleConnect = async () => {
    setBusyAction('connect');
    setFeedback('');
    try {
      const res = await connectChromeOneClick(targetUrl.trim() || 'https://www.google.com');
      setFeedback(res?.mensagem || res?.message || 'Conexão com o Chrome iniciada.');
      await loadStatus();
    } catch (e: any) {
      setFeedback(`Erro ao conectar ao Chrome: ${e.message}`);
    } finally {
      setBusyAction('');
    }
  };

  const handlePause = async () => {
    setBusyAction('pause');
    try {
      const res = await toggleChromePause();
      setFeedback(res?.paused ? 'Exploração do Chrome pausada.' : 'Exploração do Chrome retomada.');
      await loadStatus();
    } catch (e: any) {
      setFeedback(`Erro ao alternar pausa: ${e.message}`);
    } finally {
      setBusyAction('');
    }
  };

  const handleShortcut = async () => {
    setBusyAction('shortcut');
    try {
      const res = await createChromeShortcut();
      setFeedback(res?.mensagem || res?.path || 'Atalho do Chrome Companion criado.');
    } catch (e: any) {
      setFeedback(`Erro ao criar atalho: ${e.message}`);
    } finally {
      setBusyAction('');
    }
  };

  const connected = Boolean(status?.connected || status?.cdp_ready || status?.chrome_running);
  const paused = Boolean(status?.paused);

  return (
    <div className="library-scroller">
      <section className="chat-library">
        <header>
          <div>
            <h1 className="flex items-center gap-3">
              <Chrome className="text-[var(--accent)]" size={28} />
              Exploração do Chrome
            </h1>
          </div>
          <button type="button" className="secondary-button" onClick={loadStatus} disabled={loading}>
            <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
            Atualizar status
          </button>
        </header>
        <p className="library-description">
          Conecte o Mako diretamente ao seu Google Chrome real (com seus logins e abas) via CDP e
          extensão Mako Companion.
        </p>

        {feedback && <div className="settings-notice">{feedback}</div>}

        <div className="mako-feature-grid">
          <div className="mako-card">
            <h3>
              {connected ? (
                <CheckCircle2 size={17} className="text-emerald-400" />
              ) : (
                <AlertCircle size={17} className="text-[var(--accent)]" />
              )}
              Status da Ponte Chrome
            </h3>
            <p>
              Estado:{' '}
              <strong>
                {loading
                  ? 'Verificando…'
                  : connected
                    ? paused
                      ? 'Conectado (Pausado)'
                      : 'Conectado e pronto'
                    : 'Aguardando conexão'}
              </strong>
              {status?.cdp_port ? ` · Porta CDP ${status.cdp_port}` : ''}
            </p>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                className="primary-button"
                onClick={handleConnect}
                disabled={busyAction !== ''}
              >
                <Play size={14} />
                {busyAction === 'connect' ? 'Conectando…' : 'Conectar Chrome (1 clique)'}
              </button>
              <button
                type="button"
                className="secondary-button"
                onClick={handlePause}
                disabled={busyAction !== ''}
              >
                <Pause size={14} />
                {paused ? 'Retomar' : 'Pausar'}
              </button>
            </div>
          </div>

          <div className="mako-card">
            <h3>
              <ExternalLink size={17} className="text-[var(--accent)]" />
              Abrir URL & Atalho
            </h3>
            <p>Defina a URL inicial ao abrir o Chrome acompanhado pelo Mako ou crie o atalho na Área de Trabalho.</p>
            <div className="flex gap-2 mb-3">
              <input
                value={targetUrl}
                onChange={(e) => setTargetUrl(e.target.value)}
                placeholder="https://..."
                className="flex-1 px-3 py-2 text-xs rounded-lg bg-[var(--bg-primary)] border border-[var(--border-light)] text-[var(--text-primary)]"
              />
            </div>
            <button
              type="button"
              className="secondary-button"
              onClick={handleShortcut}
              disabled={busyAction !== ''}
            >
              <Link2 size={14} />
              Criar atalho Chrome + Mako
            </button>
          </div>
        </div>

        <div className="mako-card">
          <h3>Ações rápidas de navegação assistida</h3>
          <p>Envie uma missão direta para o Mako explorar páginas no seu Chrome conectado:</p>
          <div className="flex flex-wrap gap-2">
            {[
              'Abra meu Chrome e resuma a aba ativa com pontos-chave verificados',
              '/deep-research Pesquise referências recentes sobre o tópico atual e salve um dossiê',
              'Verifique no Chrome as notificações ou páginas abertas e organize em um resumo',
            ].map((prompt) => (
              <button
                key={prompt}
                type="button"
                className="secondary-button text-xs"
                onClick={() => onSendToChat(prompt)}
              >
                {prompt}
              </button>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
