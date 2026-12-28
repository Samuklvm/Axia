/**
 * Adapted from Open-claude (`src/components/Sidebar.jsx`, MIT License)
 * fused with LibreChat navigation/pinning, Mako Studio branding + new Mako icon,
 * and Mako's Chrome Exploration + Study Mode views.
 */
import { useEffect, useRef, useState } from 'react';
import {
  PanelLeft,
  SquarePen,
  Search,
  MessageSquare,
  Shapes,
  Terminal,
  Chrome,
  BookOpen,
  MoreHorizontal,
  Pencil,
  Pin,
  Trash2,
  Settings,
  ChevronDown,
  EyeOff,
  Download,
  Keyboard,
  Sun,
  Moon,
} from 'lucide-react';
import { Menu } from './Menu';
import { Dialog } from './Dialog';
import { useChat } from '../context/ChatContext';
import { useTheme } from '../context/ThemeContext';
import { conversationMarkdown, downloadText } from '../lib/chat-ui';

export function Sidebar({
  open,
  onToggle,
  view,
  onNavigate,
  onNewChat,
  onCancelGeneration,
  onSelectChat,
  onSettings,
  onShortcuts,
  onPrivateChat,
  onOpenFragments,
}) {
  const {
    chats,
    currentChatId,
    userName,
    renameChat,
    deleteChat,
    togglePinChat,
    isIncognitoMode,
    currentModel,
  } = useChat();
  const { isDarkMode, toggleTheme } = useTheme();
  const [editing, setEditing] = useState(null);
  const [title, setTitle] = useState('');
  const [deleting, setDeleting] = useState(null);
  const sidebar = useRef(null);

  useEffect(() => {
    if (!open || !window.matchMedia('(max-width: 767px)').matches) return;
    const previous = document.activeElement;
    sidebar.current?.querySelector('button')?.focus();
    const trap = (event) => {
      if (event.key !== 'Tab' || document.querySelector('dialog[open], [role="menu"]')) return;
      const items = [...(sidebar.current?.querySelectorAll('button:not(:disabled)') || [])].filter(
        (item) => item.getClientRects().length,
      );
      if (!items.length) return;
      if (event.shiftKey && document.activeElement === items[0]) {
        event.preventDefault();
        items.at(-1)?.focus();
      } else if (!event.shiftKey && document.activeElement === items.at(-1)) {
        event.preventDefault();
        items[0]?.focus();
      }
    };
    document.addEventListener('keydown', trap);
    return () => {
      document.removeEventListener('keydown', trap);
      if (previous?.isConnected && !document.querySelector('dialog[open]')) previous.focus();
    };
  }, [open]);

  const activeChats = chats.filter((chat) => chat.messages.length > 0 || chat.backendSessionId);
  const pinnedChats = activeChats.filter((chat) => chat.pinned);
  const recentChats = activeChats.filter((chat) => !chat.pinned).slice(0, 30);

  const renderChatRow = (chat) => (
    <div
      key={chat.id}
      className={`recent-row ${!isIncognitoMode && chat.id === currentChatId && view === 'chat' ? 'is-active' : ''}`}
    >
      <button className="recent-title" onClick={() => onSelectChat(chat.id)} title={chat.title}>
        {chat.pinned && <Pin size={12} className="shrink-0 text-[var(--accent)]" />}
        <span className="truncate">{chat.title}</span>
      </button>
      <Menu
        label={`Opções para ${chat.title}`}
        trigger={<MoreHorizontal size={16} />}
        align="right"
        className="recent-menu"
      >
        <button role="menuitem" onClick={() => togglePinChat(chat.id)}>
          <Pin size={15} />
          {chat.pinned ? 'Desafixar' : 'Fixar conversa'}
        </button>
        <button
          role="menuitem"
          onClick={() => {
            setEditing(chat);
            setTitle(chat.title);
          }}
        >
          <Pencil size={15} />
          Renomear
        </button>
        <button
          role="menuitem"
          onClick={() => downloadText(`${chat.title || 'conversa'}.md`, conversationMarkdown(chat))}
        >
          <Download size={15} />
          Exportar (.md)
        </button>
        <div className="menu-separator" />
        <button role="menuitem" className="danger-text" onClick={() => setDeleting(chat)}>
          <Trash2 size={15} />
          Excluir
        </button>
      </Menu>
    </div>
  );

  return (
    <>
      {open && <button className="sidebar-scrim" onClick={onToggle} aria-label="Fechar navegação" />}
      <aside
        ref={sidebar}
        className={`oc-sidebar ${open ? 'is-open' : 'is-collapsed'}`}
        aria-label="Navegação principal"
      >
        <div className="sidebar-heading pywebview-drag-region">
          <button className="wordmark no-drag" onClick={onNewChat} aria-label="Início do Mako Studio">
            <img src="/mako-icon.png" alt="Mako Studio" />
            <span>Mako Studio</span>
          </button>
          <button
            className="icon-button no-drag"
            onClick={onToggle}
            aria-label={open ? 'Recolher barra lateral' : 'Expandir barra lateral'}
            title={open ? 'Recolher barra lateral (Ctrl+B)' : 'Expandir barra lateral (Ctrl+B)'}
          >
            <PanelLeft size={18} />
          </button>
        </div>

        <nav className="sidebar-nav">
          <button className="nav-item nav-new" onClick={onNewChat} title="Nova conversa (Ctrl+K)">
            <SquarePen size={17} />
            <span>Nova conversa</span>
            <kbd>Ctrl K</kbd>
          </button>
          <button
            className={`nav-item ${view === 'chats' ? 'is-active' : ''}`}
            onClick={() => onNavigate('chats')}
            title="Buscar conversas"
          >
            <Search size={17} />
            <span>Buscar</span>
          </button>
          <button
            className={`nav-item ${view === 'history' ? 'is-active' : ''}`}
            onClick={() => onNavigate('history')}
            title="Todas as conversas"
          >
            <MessageSquare size={17} />
            <span>Conversas</span>
          </button>
          <button
            className={`nav-item ${view === 'artifacts' ? 'is-active' : ''}`}
            onClick={() => onNavigate('artifacts')}
            title="Artifacts gerados"
          >
            <Shapes size={17} />
            <span>Artifacts</span>
          </button>
          <button
            className="nav-item"
            onClick={onOpenFragments}
            title="Abrir Live Sandbox Fragments"
          >
            <Terminal size={17} />
            <span>Fragments</span>
          </button>
          <button
            className={`nav-item ${view === 'chrome' ? 'is-active' : ''}`}
            onClick={() => onNavigate('chrome')}
            title="Exploração do Google Chrome"
          >
            <Chrome size={17} />
            <span>Chrome</span>
          </button>
          <button
            className={`nav-item ${view === 'study' ? 'is-active' : ''}`}
            onClick={() => onNavigate('study')}
            title="Modo de Estudos & Mako Lab"
          >
            <BookOpen size={17} />
            <span>Estudos</span>
          </button>
        </nav>

        <div className="sidebar-recents">
          {pinnedChats.length > 0 && (
            <>
              <h2>Fixadas</h2>
              <div className="mb-3 flex flex-col gap-0.5">{pinnedChats.map(renderChatRow)}</div>
            </>
          )}
          <h2>Recentes</h2>
          <div className="recent-list">
            {recentChats.map(renderChatRow)}
            {!activeChats.length && (
              <p className="sidebar-empty">Suas conversas com o Mako aparecerão aqui.</p>
            )}
          </div>
        </div>

        <div className="sidebar-profile">
          <Menu
            label="Menu da conta"
            placement="top"
            trigger={
              <>
                <span className="avatar">{(userName || 'MK').slice(0, 2).toUpperCase()}</span>
                <span className="profile-name">
                  {userName || 'Workspace Mako'}
                  <small>{currentModel?.name || 'Mako Local'}</small>
                </span>
                <ChevronDown size={15} />
              </>
            }
          >
            <div className="menu-heading">Mako Studio · Axia</div>
            <button role="menuitem" onClick={onSettings}>
              <Settings size={16} />
              Configurações
            </button>
            <button role="menuitem" onClick={toggleTheme}>
              {isDarkMode ? <Sun size={16} /> : <Moon size={16} />}
              {isDarkMode ? 'Mudar para tema claro' : 'Mudar para tema escuro'}
            </button>
            <button role="menuitem" onClick={onPrivateChat}>
              <EyeOff size={16} />
              {isIncognitoMode ? 'Sair do modo anônimo' : 'Iniciar modo anônimo'}
            </button>
            <button role="menuitem" onClick={onShortcuts}>
              <Keyboard size={16} />
              Atalhos de teclado
            </button>
          </Menu>
        </div>
      </aside>

      <Dialog
        open={!!editing}
        onClose={() => setEditing(null)}
        title="Renomear conversa"
        className="small-dialog"
      >
        <form
          className="dialog-content"
          onSubmit={(event) => {
            event.preventDefault();
            if (editing) renameChat(editing.id, title);
            setEditing(null);
          }}
        >
          <label className="field-label" htmlFor="chat-title">
            Nome da conversa
          </label>
          <input
            autoFocus
            id="chat-title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            maxLength={120}
          />
          <div className="dialog-actions">
            <button type="button" className="secondary-button" onClick={() => setEditing(null)}>
              Cancelar
            </button>
            <button className="primary-button" disabled={!title.trim()}>
              Salvar
            </button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={!!deleting}
        onClose={() => setDeleting(null)}
        title="Excluir conversa?"
        className="small-dialog"
      >
        <div className="dialog-content">
          <p>“{deleting?.title}” será removida permanentemente. Esta ação não pode ser desfeita.</p>
          <div className="dialog-actions">
            <button className="secondary-button" onClick={() => setDeleting(null)}>
              Cancelar
            </button>
            <button
              className="danger-button"
              onClick={() => {
                if (deleting?.id === currentChatId) onCancelGeneration();
                if (deleting) deleteChat(deleting.id);
                setDeleting(null);
              }}
            >
              Excluir conversa
            </button>
          </div>
        </div>
      </Dialog>
    </>
  );
}
