/**
 * Adapted from Open-claude (`src/components/ChatWorkspace.jsx`, MIT License)
 * fused with:
 *  - LibreChat branching (`branchView` + `selectBranchSibling`), presets (`ParameterDrawer`),
 *    global search, and keyboard shortcuts (`KeyboardShortcutsModal`)
 *  - Unified `MakoWorkbench` (Open Artifacts + E2B Fragments resizable split-view)
 *  - Retained Mako features: `ChromeExploreView` & `StudyModeView`
 */
import { useEffect, useRef, useState } from 'react';
import {
  ArrowDown,
  ChevronDown,
  Download,
  EyeOff,
  Search,
  MessageSquare,
  PanelLeft,
  Shapes,
  SquarePen,
  Copy,
  Pencil,
  Trash2,
  X,
  Code,
  GraduationCap,
  Chrome,
  Sparkles,
  Terminal,
  PanelRight,
  Pin,
} from 'lucide-react';
import { useChat } from '../context/ChatContext';
import { Sidebar } from './Sidebar';
import { ChatComposer } from './ChatComposer';
import { ChatMessage } from './ChatMessage';
import { SettingsModal } from './SettingsModal';
import { MakoWorkbench } from './MakoWorkbench';
import { ChromeExploreView } from './ChromeExploreView';
import { StudyModeView } from './StudyModeView';
import { WindowControls, callWindowBridge } from './WindowControls';
import { ParameterDrawer } from '@/librechat/ParameterDrawer';
import { KeyboardShortcutsModal } from '@/librechat/KeyboardShortcutsModal';
import { Dialog } from './Dialog';
import { Menu } from './Menu';
import { conversationMarkdown, downloadText } from '../lib/chat-ui';

const starters = [
  {
    name: 'Código & Sandbox',
    icon: Code,
    prompts: [
      'Crie um dashboard HTML interativo com métricas do sistema em tempo real',
      'Escreva um script Python que calcula números primos e exibe estatísticas no Fragments',
      'Crie um componente React interativo de Pomodoro com tema escuro',
    ],
  },
  {
    name: 'Modo Estudo',
    icon: GraduationCap,
    prompts: [
      '/deep-research Explique compressão sem perdas em redes MoE e crie um resumo didático',
      'Monte um plano de estudos completo sobre compiladores SSA e otimização AVX2',
      'Explique de forma clara e com exemplos práticos como funciona atenção esparsa',
    ],
  },
  {
    name: 'Chrome',
    icon: Chrome,
    prompts: [
      'Explore no meu Chrome a aba atual e faça um resumo estruturado dos principais pontos',
      'Pesquise documentação atualizada e organize as fontes verificadas',
    ],
  },
  {
    name: 'Diagramas & Ideias',
    icon: Sparkles,
    prompts: [
      'Gere um diagrama Mermaid mostrando a arquitetura do Mako Studio + Axia',
      'Crie um gráfico vetorial SVG moderno explicando um pipeline de dados',
    ],
  },
];

export function ChatWorkspace(props) {
  const {
    messages,
    branchView,
    selectBranchSibling,
    chats,
    currentChat,
    currentChatId,
    userName,
    createNewChat,
    switchToChat,
    deleteChat,
    renameChat,
    togglePinChat,
    artifacts,
    fragments,
    workbenchOpen,
    setWorkbenchOpen,
    workbenchMode,
    setWorkbenchMode,
    currentArtifactId,
    setCurrentArtifactId,
    currentFragmentId,
    setCurrentFragmentId,
    runFragment,
    runArtifactInFragments,
    updateFragment,
    addFragment,
    isFragmentRunning,
    fragmentTab,
    setFragmentTab,
    isIncognitoMode,
    toggleIncognitoMode,
    persistenceError,
    backendStatus,
    presets,
    activePresetId,
    applyPreset,
    addPreset,
    removePreset,
    effort,
    setEffort,
    temperature,
    setTemperature,
    customSystemPrompt,
    setCustomSystemPrompt,
  } = useChat();

  const [view, setView] = useState('chat'); // 'chat' | 'history' | 'artifacts' | 'chrome' | 'study'
  const [sidebarOpen, setSidebarOpen] = useState(
    () =>
      !window.matchMedia('(max-width: 767px)').matches &&
      localStorage.getItem('mako_sidebar_open') !== 'false',
  );
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [paramsOpen, setParamsOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState(null);
  const [showJump, setShowJump] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [deleting, setDeleting] = useState(false);
  const [editingMsg, setEditingMsg] = useState(null);
  const [editDraft, setEditDraft] = useState('');
  const [notice, setNotice] = useState('');

  const scroller = useRef(null);
  const inputRef = useRef(null);
  const follow = useRef(true);
  const empty = messages.length === 0;

  const clearDraft = () => {
    props.setInput('');
    props.setSelectedImage(null);
    props.setSelectedFiles([]);
    props.setComposerError('');
  };

  const closeMobileSidebar = () => {
    if (window.matchMedia('(max-width: 767px)').matches) setSidebarOpen(false);
  };

  const navigate = (next) => {
    if (next === 'chats') {
      setQuery('');
      setSearchOpen(true);
    } else {
      setView(next);
    }
    closeMobileSidebar();
  };

  const newChat = () => {
    props.onNewChat();
    clearDraft();
    setView('chat');
    setCategory(null);
    follow.current = true;
    closeMobileSidebar();
  };

  const selectChat = (id) => {
    props.onStop();
    switchToChat(id);
    clearDraft();
    setView('chat');
    setSearchOpen(false);
    follow.current = true;
    closeMobileSidebar();
  };

  const privateChat = () => {
    props.onStop();
    toggleIncognitoMode();
    clearDraft();
    setView('chat');
    closeMobileSidebar();
  };

  const openFragmentsSandbox = () => {
    if (fragments.length === 0) {
      addFragment({
        title: 'Python Sandbox · Mako',
        template: 'code-interpreter-v1',
        file_path: 'script.py',
        code: `# Sandbox Python do Mako Studio\nimport math\n\nvalores = [round(math.sin(x / 2), 3) for x in range(8)]\nprint("Mako Fragments ativo!", valores)\n`,
      });
    }
    setWorkbenchMode('fragments');
    setWorkbenchOpen(true);
    setView('chat');
    closeMobileSidebar();
  };

  const sendQuickPrompt = (prompt) => {
    setView('chat');
    props.setInput(prompt);
    setTimeout(() => inputRef.current?.focus(), 40);
  };

  useEffect(() => {
    const onKey = (event) => {
      const hasDialog = Boolean(document.querySelector('dialog[open]'));
      if ((event.ctrlKey || event.metaKey) && !event.shiftKey && event.key.toLowerCase() === 'k' && !hasDialog) {
        event.preventDefault();
        newChat();
      } else if ((event.ctrlKey || event.metaKey) && event.shiftKey && event.key.toLowerCase() === 'f') {
        event.preventDefault();
        setQuery('');
        setSearchOpen(true);
      } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'b' && !hasDialog) {
        event.preventDefault();
        toggleSidebar();
      } else if ((event.ctrlKey || event.metaKey) && event.shiftKey && event.key.toLowerCase() === 'i') {
        event.preventDefault();
        privateChat();
      } else if ((event.ctrlKey || event.metaKey) && event.key === '/') {
        event.preventDefault();
        setShortcutsOpen((v) => !v);
      } else if (event.key === 'Escape' && window.matchMedia('(max-width: 767px)').matches) {
        setSidebarOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  useEffect(() => {
    if (view !== 'chat') return;
    const element = scroller.current;
    if (element && follow.current) element.scrollTop = element.scrollHeight;
  }, [messages, props.streamingMessage, props.streamingThinking, view, currentChatId]);

  const toggleSidebar = () =>
    setSidebarOpen((previous) => {
      const next = !previous;
      if (!window.matchMedia('(max-width: 767px)').matches) {
        localStorage.setItem('mako_sidebar_open', String(next));
      }
      return next;
    });

  const filteredChats = chats.filter(
    (chat) =>
      (chat.messages.length > 0 || chat.backendSessionId) &&
      `${chat.title} ${chat.messages.map((m) => m.content).join(' ')}`
        .toLowerCase()
        .includes(query.toLowerCase()),
  );

  const allArtifacts = isIncognitoMode
    ? artifacts.map((a) => ({ ...a, chatId: currentChatId }))
    : chats.flatMap((chat) => (chat.artifacts || []).map((a) => ({ ...a, chatId: chat.id })));

  const renderedStream = props.isArtifactsEnabled
    ? props.cleanStreamingMessage(props.streamingMessage)
    : { text: props.streamingMessage, artifactInFlight: false };

  const composer = (
    <ChatComposer
      input={props.input}
      setInput={props.setInput}
      inputRef={inputRef}
      onSend={() => {
        follow.current = true;
        props.onSend();
      }}
      onStop={props.onStop}
      onPaste={props.onPaste}
      selectedImage={props.selectedImage}
      onImageSelect={props.setSelectedImage}
      selectedFiles={props.selectedFiles}
      setSelectedFiles={props.setSelectedFiles}
      busy={props.busy}
      empty={empty}
      searchEnabled={props.isSearchEnabled}
      onToggleSearch={() => props.setIsSearchEnabled(!props.isSearchEnabled)}
      studyEnabled={props.isStudyEnabled}
      onToggleStudy={() => props.setIsStudyEnabled(!props.isStudyEnabled)}
      artifactsEnabled={props.isArtifactsEnabled}
      onToggleArtifacts={props.toggleArtifacts}
      onOpenParameters={() => setParamsOpen(true)}
      onSettings={() => setSettingsOpen(true)}
      error={props.composerError}
      setError={props.setComposerError}
    />
  );

  const copyConversation = async () => {
    try {
      await navigator.clipboard.writeText(conversationMarkdown(currentChat));
      setNotice('Conversa copiada em Markdown.');
    } catch {
      setNotice('Área de transferência indisponível. Use Exportar conversa.');
    }
  };

  const ramTotalMb = backendStatus?.ram?.total_mb ?? backendStatus?.ram_total_mb;
  const backendOnline = Boolean(backendStatus?.ok);

  const greetingText = () => {
    const hr = new Date().getHours();
    const saud = hr < 12 ? 'Bom dia' : hr < 18 ? 'Boa tarde' : 'Boa noite';
    return userName ? `${saud}, ${userName}` : `${saud}. Como o Mako pode ajudar?`;
  };

  return (
    <div className="oc-workspace">
      <Sidebar
        open={sidebarOpen}
        onToggle={toggleSidebar}
        view={view}
        onNavigate={navigate}
        onNewChat={newChat}
        onCancelGeneration={props.onStop}
        onSelectChat={selectChat}
        onSettings={() => {
          closeMobileSidebar();
          setSettingsOpen(true);
        }}
        onShortcuts={() => {
          closeMobileSidebar();
          setShortcutsOpen(true);
        }}
        onPrivateChat={privateChat}
        onOpenFragments={openFragmentsSandbox}
      />

      <main className={`oc-main ${!empty && view === 'chat' ? 'has-conversation' : ''}`}>
        <header
          className="workspace-header window-bar pywebview-drag-region"
          onDoubleClick={(e) => {
            if (e.target.closest('button, input, a, .no-drag, .win-controls')) return;
            callWindowBridge('alternar_maximizar');
          }}
        >
          <div className="header-left no-drag">
            <button
              className="mobile-menu icon-button"
              aria-label="Abrir navegação"
              onClick={toggleSidebar}
            >
              <PanelLeft size={19} />
            </button>
            {!empty && view === 'chat' ? (
              <Menu
                label="Opções da conversa"
                trigger={
                  <>
                    <span className="conversation-title">{currentChat.title}</span>
                    <ChevronDown size={15} />
                  </>
                }
              >
                <button role="menuitem" onClick={() => togglePinChat(currentChatId)}>
                  <Pin size={15} />
                  {currentChat.pinned ? 'Desafixar conversa' : 'Fixar conversa'}
                </button>
                <button
                  role="menuitem"
                  onClick={() => {
                    setNewTitle(currentChat.title);
                    setRenaming(true);
                  }}
                >
                  <Pencil size={15} />
                  Renomear
                </button>
                <button role="menuitem" onClick={copyConversation}>
                  <Copy size={15} />
                  Copiar conversa (.md)
                </button>
                <button
                  role="menuitem"
                  onClick={() =>
                    downloadText(`${currentChat.title || 'mako'}.md`, conversationMarkdown(currentChat))
                  }
                >
                  <Download size={15} />
                  Exportar conversa (.md)
                </button>
                <div className="menu-separator" />
                <button role="menuitem" className="danger-text" onClick={() => setDeleting(true)}>
                  <Trash2 size={15} />
                  Excluir conversa
                </button>
              </Menu>
            ) : (
              <span className="text-xs font-medium text-[var(--text-secondary)]">
                {view === 'chrome'
                  ? 'Exploração do Chrome'
                  : view === 'study'
                    ? 'Modo de Estudos & Mako Lab'
                    : view === 'artifacts'
                      ? 'Artifacts'
                      : view === 'history'
                        ? 'Histórico de Conversas'
                        : isIncognitoMode
                          ? 'Modo Anônimo'
                          : 'Nova conversa'}
              </span>
            )}
          </div>

          <div className="header-right no-drag">
            <button
              type="button"
              className={`status-pill ${backendOnline ? 'is-online' : ''}`}
              onClick={() => setSettingsOpen(true)}
              title="Status do Core Mako & RAM UMA"
            >
              <span className="dot" />
              <span>
                {backendOnline
                  ? `Mako Core · ${ramTotalMb ? `${Math.round(ramTotalMb)} MiB` : 'Online'}`
                  : 'Mako Core'}
              </span>
            </button>

            {isIncognitoMode && (
              <span className="incognito-label">
                <EyeOff size={13} />
                Anônimo
              </span>
            )}

            <button
              type="button"
              className={`icon-button ${isIncognitoMode ? 'is-selected' : ''}`}
              aria-label={isIncognitoMode ? 'Sair do modo anônimo' : 'Ativar modo anônimo'}
              title={isIncognitoMode ? 'Sair do modo anônimo' : 'Ativar modo anônimo (Ctrl+Shift+I)'}
              onClick={privateChat}
            >
              <EyeOff size={18} />
            </button>

            <button
              type="button"
              className={`icon-button ${workbenchOpen ? 'is-selected' : ''}`}
              aria-label={workbenchOpen ? 'Fechar Workbench' : 'Abrir Workbench (Artifacts & Fragments)'}
              title="Mako Workbench (Artifacts & Fragments)"
              onClick={() => setWorkbenchOpen((v) => !v)}
            >
              <PanelRight size={18} />
            </button>
            {!workbenchOpen && <WindowControls />}
          </div>
        </header>

        {persistenceError && (
          <div className="workspace-notice" role="alert">
            {persistenceError}
          </div>
        )}
        {notice && (
          <div className="workspace-notice" role="status">
            <span>{notice}</span>
            <button
              className="icon-button"
              aria-label="Fechar notificação"
              onClick={() => setNotice('')}
            >
              <X size={14} />
            </button>
          </div>
        )}

        {view === 'chat' && (
          <>
            {empty ? (
              <div className="welcome-scroller">
                <section className="welcome-screen">
                  <h1 className="welcome-greeting">
                    <img src="/mako-icon.png" alt="Mako Studio" />
                    <span>{greetingText()}</span>
                  </h1>
                  {composer}
                  <div className="starter-chips">
                    {starters.map((item) => (
                      <button
                        key={item.name}
                        className={category?.name === item.name ? 'is-selected' : ''}
                        onClick={() => setCategory(category?.name === item.name ? null : item)}
                      >
                        <item.icon size={15} />
                        {item.name}
                      </button>
                    ))}
                  </div>
                  {category && (
                    <div className="starter-prompts">
                      <div>
                        <span>{category.name}</span>
                        <button
                          className="icon-button"
                          aria-label="Fechar sugestões"
                          onClick={() => setCategory(null)}
                        >
                          <X size={14} />
                        </button>
                      </div>
                      {category.prompts.map((prompt) => (
                        <button
                          key={prompt}
                          onClick={() => {
                            props.setInput(prompt);
                            inputRef.current?.focus();
                          }}
                        >
                          <span>{prompt}</span>
                          <SquarePen size={14} />
                        </button>
                      ))}
                    </div>
                  )}
                  {isIncognitoMode && (
                    <p className="welcome-note">
                      Modo anônimo ativo — esta conversa não será gravada em disco nem na memória.
                    </p>
                  )}
                </section>
              </div>
            ) : (
              <>
                <div
                  ref={scroller}
                  className="conversation-scroller"
                  onScroll={(event) => {
                    const el = event.currentTarget;
                    follow.current = el.scrollHeight - el.scrollTop - el.clientHeight < 100;
                    setShowJump(!follow.current);
                  }}
                >
                  <div className="conversation-content">
                    {branchView.map((item) => (
                      <ChatMessage
                        key={item.message.id}
                        message={item.message}
                        siblingIndex={item.siblingIndex}
                        siblingCount={item.siblingCount}
                        onSelectSibling={(nextIdx) => {
                          const targetId = item.siblingIds[nextIdx];
                          if (targetId) selectBranchSibling(item.parentKey, targetId);
                        }}
                        onEdit={
                          item.message.role === 'user'
                            ? (msg) => {
                                setEditingMsg(msg);
                                setEditDraft(msg.content);
                              }
                            : undefined
                        }
                        onRetry={
                          !props.isStreaming && item.message.role === 'assistant'
                            ? (msg) => props.onRetry(msg)
                            : undefined
                        }
                      />
                    ))}

                    {props.isStreaming && (props.streamingMessage || props.streamingThinking) && (
                      <ChatMessage
                        streaming
                        message={{
                          id: 'streaming',
                          role: 'assistant',
                          content: renderedStream.text || '',
                          metadata: { thinking: props.streamingThinking },
                        }}
                      />
                    )}

                    {props.busy && (
                      <div className="generation-status" role="status">
                        <img src="/mako-icon.png" alt="" className="thinking-mark" />
                        <span>
                          {props.toolActivity ||
                            (renderedStream.artifactInFlight
                              ? 'Construindo artefato…'
                              : props.streamingMessage
                                ? 'Respondendo…'
                                : 'Pensando…')}
                        </span>
                        <span className="loading-dots">
                          <i />
                          <i />
                          <i />
                        </span>
                      </div>
                    )}
                  </div>
                </div>

                <footer className="conversation-footer">
                  {showJump && (
                    <button
                      className="jump-button"
                      aria-label="Ir para a última mensagem"
                      onClick={() => {
                        scroller.current?.scrollTo({
                          top: scroller.current.scrollHeight,
                          behavior: 'smooth',
                        });
                        follow.current = true;
                        setShowJump(false);
                      }}
                    >
                      <ArrowDown size={16} />
                    </button>
                  )}
                  {composer}
                  <p className="composer-footnote">
                    Mako Studio · Plataforma Axia · Artifacts & Live Sandbox Fragments
                  </p>
                </footer>
              </>
            )}
          </>
        )}

        {view === 'history' && (
          <div className="library-scroller">
            <section className="chat-library">
              <header>
                <h1>Suas conversas</h1>
                <button className="primary-button" onClick={newChat}>
                  <SquarePen size={15} />
                  Nova conversa
                </button>
              </header>
              <label className="library-search">
                <Search size={16} />
                <input
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Buscar por título ou conteúdo…"
                  aria-label="Buscar conversas"
                />
              </label>
              <div className="chat-library-list">
                {filteredChats.map((chat) => (
                  <button key={chat.id} onClick={() => selectChat(chat.id)}>
                    <MessageSquare size={18} className="text-[var(--accent)] shrink-0" />
                    <span className="min-w-0">
                      <strong className="truncate">{chat.title}</strong>
                      <small>
                        {chat.messages.length} mensagens ·{' '}
                        {new Date(chat.updatedAt || chat.createdAt || Date.now()).toLocaleDateString(
                          'pt-BR',
                          { day: '2-digit', month: 'short' },
                        )}
                      </small>
                    </span>
                  </button>
                ))}
                {!filteredChats.length && (
                  <div className="library-empty">
                    <MessageSquare size={28} />
                    <h2>{query ? 'Nenhuma conversa encontrada' : 'Comece uma nova conversa'}</h2>
                    <p>
                      {query
                        ? 'Tente outro termo de busca.'
                        : 'Suas conversas locais com o Mako aparecerão organizadas aqui.'}
                    </p>
                  </div>
                )}
              </div>
            </section>
          </div>
        )}

        {view === 'artifacts' && (
          <div className="library-scroller">
            <section className="chat-library">
              <header>
                <h1>Artifacts & Fragments</h1>
                <button className="secondary-button" onClick={openFragmentsSandbox}>
                  <Terminal size={15} />
                  Abrir Fragments Sandbox
                </button>
              </header>
              <p className="library-description">
                Artefatos interativos (HTML, React, SVG, Mermaid, Markdown) criados nas suas
                conversas.
              </p>
              <div className="artifact-grid">
                {allArtifacts.map((artifact) => (
                  <button
                    className="artifact-card"
                    key={`${artifact.chatId}-${artifact.id}`}
                    onClick={() => {
                      props.onStop();
                      if (!isIncognitoMode && artifact.chatId !== currentChatId) {
                        switchToChat(artifact.chatId);
                      }
                      setCurrentArtifactId(artifact.id);
                      setWorkbenchMode('artifacts');
                      setWorkbenchOpen(true);
                      setView('chat');
                    }}
                  >
                    <span className="artifact-icon">
                      <Shapes size={20} />
                    </span>
                    <span>
                      <strong>{artifact.title}</strong>
                      <small>{artifact.type}</small>
                    </span>
                  </button>
                ))}
              </div>
              {!allArtifacts.length && (
                <div className="library-empty">
                  <Shapes size={30} />
                  <h2>Nenhum artefato ainda</h2>
                  <p>
                    Peça ao Mako para criar uma página HTML, componente React, diagrama Mermaid ou
                    script para vê-lo ao vivo no Workbench.
                  </p>
                  <button className="primary-button" onClick={newChat}>
                    Iniciar conversa
                  </button>
                </div>
              )}
            </section>
          </div>
        )}

        {view === 'chrome' && <ChromeExploreView onSendToChat={sendQuickPrompt} />}
        {view === 'study' && <StudyModeView onSendToChat={sendQuickPrompt} />}
      </main>

      <MakoWorkbench
        open={workbenchOpen}
        mode={workbenchMode}
        onModeChange={setWorkbenchMode}
        onClose={() => setWorkbenchOpen(false)}
        artifacts={artifacts}
        currentArtifactId={currentArtifactId}
        onSelectArtifact={setCurrentArtifactId}
        fragments={fragments}
        currentFragmentId={currentFragmentId}
        onSelectFragment={setCurrentFragmentId}
        onRunArtifactInFragments={runArtifactInFragments}
        onExecuteFragment={runFragment}
        onUpdateFragment={updateFragment}
        isFragmentRunning={isFragmentRunning}
        fragmentTab={fragmentTab}
        onFragmentTabChange={setFragmentTab}
        isChatLoading={props.busy}
      />

      <SettingsModal isOpen={settingsOpen} onClose={() => setSettingsOpen(false)} />

      <ParameterDrawer
        open={paramsOpen}
        onClose={() => setParamsOpen(false)}
        presets={presets}
        activePresetId={activePresetId}
        effort={effort}
        temperature={temperature}
        customSystemPrompt={customSystemPrompt}
        onSelectPreset={applyPreset}
        onSavePreset={addPreset}
        onDeletePreset={removePreset}
        onUpdateParams={(next) => {
          if (next.effort !== undefined) setEffort(next.effort);
          if (next.temperature !== undefined) setTemperature(next.temperature);
          if (next.customSystemPrompt !== undefined) setCustomSystemPrompt(next.customSystemPrompt);
        }}
      />

      <KeyboardShortcutsModal open={shortcutsOpen} onClose={() => setShortcutsOpen(false)} />

      <Dialog
        open={searchOpen}
        onClose={() => setSearchOpen(false)}
        title="Buscar no histórico"
        className="search-dialog"
      >
        <div className="search-dialog-content">
          <label className="library-search">
            <Search size={17} />
            <input
              autoFocus
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Digite palavras-chave de título ou mensagens…"
              aria-label="Buscar conversas"
            />
          </label>
          <div className="search-results">
            {filteredChats.map((chat) => (
              <button key={chat.id} onClick={() => selectChat(chat.id)}>
                <MessageSquare size={17} className="text-[var(--accent)]" />
                <span>
                  {chat.title}
                  <small>
                    {chat.messages
                      .find((m) => m.content.toLowerCase().includes(query.toLowerCase()))
                      ?.content.slice(0, 100)}
                  </small>
                </span>
              </button>
            ))}
            {!filteredChats.length && (
              <p className="menu-note">
                {query ? 'Nenhuma conversa encontrada.' : 'Nenhuma conversa salva ainda.'}
              </p>
            )}
          </div>
        </div>
      </Dialog>

      <Dialog
        open={renaming}
        onClose={() => setRenaming(false)}
        title="Renomear conversa"
        className="small-dialog"
      >
        <form
          className="dialog-content"
          onSubmit={(event) => {
            event.preventDefault();
            renameChat(currentChatId, newTitle);
            setRenaming(false);
          }}
        >
          <label className="field-label" htmlFor="conversation-name">
            Nome da conversa
          </label>
          <input
            autoFocus
            id="conversation-name"
            value={newTitle}
            onChange={(event) => setNewTitle(event.target.value)}
            maxLength={120}
          />
          <div className="dialog-actions">
            <button type="button" className="secondary-button" onClick={() => setRenaming(false)}>
              Cancelar
            </button>
            <button className="primary-button" disabled={!newTitle.trim()}>
              Salvar
            </button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={deleting}
        onClose={() => setDeleting(false)}
        title="Excluir conversa?"
        className="small-dialog"
      >
        <div className="dialog-content">
          <p>Isso removerá “{currentChat.title}” permanentemente. Não é possível desfazer.</p>
          <div className="dialog-actions">
            <button className="secondary-button" onClick={() => setDeleting(false)}>
              Cancelar
            </button>
            <button
              className="danger-button"
              onClick={() => {
                props.onStop();
                deleteChat(currentChatId);
                setDeleting(false);
              }}
            >
              Excluir conversa
            </button>
          </div>
        </div>
      </Dialog>

      <Dialog
        open={!!editingMsg}
        onClose={() => setEditingMsg(null)}
        title="Editar mensagem (nova ramificação)"
      >
        <form
          className="dialog-content"
          onSubmit={(event) => {
            event.preventDefault();
            if (editingMsg && editDraft.trim()) {
              props.onEditBranch(editingMsg, editDraft);
            }
            setEditingMsg(null);
          }}
        >
          <label className="field-label" htmlFor="edit-branch-input">
            Editar texto criará uma nova ramificação preservando o histórico anterior
          </label>
          <textarea
            id="edit-branch-input"
            rows={4}
            value={editDraft}
            onChange={(e) => setEditDraft(e.target.value)}
            className="w-full p-3 rounded-lg bg-[var(--bg-primary)] border border-[var(--border-light)] text-[var(--text-primary)]"
          />
          <div className="dialog-actions">
            <button type="button" className="secondary-button" onClick={() => setEditingMsg(null)}>
              Cancelar
            </button>
            <button type="submit" className="primary-button" disabled={!editDraft.trim()}>
              Enviar nova ramificação
            </button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
