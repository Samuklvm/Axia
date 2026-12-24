/**
 * Adapted from Open-claude (`src/components/ChatMessage.jsx`, MIT License)
 * fused with:
 *  - LibreChat `SiblingSwitch` (`< 1 / N >` message branching)
 *  - Open Artifacts inline cards (`parseArtifactMessage` + `:::artifact`)
 *  - E2B Fragments inline cards & "Executar no Fragments" code block action
 *  - Official Mako icon (`/mako-icon.png`) and real Mako Memory saving (`/api/save_memory`)
 */
import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { vscDarkPlus, oneLight } from 'react-syntax-highlighter/dist/esm/styles/prism';
import {
  Copy,
  Check,
  Code,
  ArrowUpRight,
  Download,
  Pencil,
  Bookmark,
  FileText,
  RefreshCw,
  Terminal,
  Play,
} from 'lucide-react';
import { useChat } from '../context/ChatContext';
import { useTheme } from '../context/ThemeContext';
import { CitationDisplay } from './CitationDisplay';
import { ThinkingDisplay } from './ThinkingDisplay';
import { SiblingSwitch } from '@/librechat/SiblingSwitch';
import { downloadText } from '../lib/chat-ui';
import { saveMakoMemory } from '@/services/makoAdapter/workspace';

function CopyButton({ text, label = 'Copiar', className = '' }) {
  const [state, setState] = useState('idle');
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setState('copied');
    } catch {
      setState('unavailable');
    }
    setTimeout(() => setState('idle'), 1800);
  };
  return (
    <button
      className={className}
      onClick={copy}
      aria-label={state === 'copied' ? 'Copiado' : label}
      title={label}
    >
      {state === 'copied' ? <Check size={14} /> : <Copy size={14} />}
      <span>{state === 'copied' ? 'Copiado' : label}</span>
    </button>
  );
}

const RUNNABLE_LANGS = new Set(['python', 'py', 'axia', 'ax', 'html', 'jsx', 'tsx', 'javascript', 'js']);

function CodeBlock({ children, onRunCode }) {
  const { isDarkMode } = useTheme();
  const child = Array.isArray(children) ? children[0] : children;
  const language = /language-([\w+-]+)/.exec(child?.props?.className || '')?.[1] || 'text';
  const code = String(child?.props?.children || '').replace(/\n$/, '');
  const canRun = RUNNABLE_LANGS.has(language.toLowerCase()) && code.trim().length > 0;

  return (
    <div className="code-block">
      <div className="code-heading">
        <span>{language !== 'text' ? language : 'código'}</span>
        <div>
          {canRun && onRunCode && (
            <button
              type="button"
              title="Executar no Fragments Sandbox"
              onClick={() => onRunCode(language.toLowerCase(), code)}
            >
              <Play size={13} className="text-[var(--accent)]" />
              Executar
            </button>
          )}
          <button
            type="button"
            aria-label="Baixar código"
            title="Baixar código"
            onClick={() =>
              downloadText(`snippet.${language === 'text' ? 'txt' : language}`, code, 'text/plain')
            }
          >
            <Download size={13} />
          </button>
          <CopyButton text={code} label="Copiar" />
        </div>
      </div>
      <SyntaxHighlighter
        language={language === 'ax' || language === 'axia' ? 'rust' : language}
        style={isDarkMode ? vscDarkPlus : oneLight}
        PreTag="div"
        customStyle={{
          margin: 0,
          background: 'transparent',
          padding: '16px 18px',
          fontSize: '13px',
          lineHeight: 1.6,
        }}
        codeTagProps={{ style: { fontFamily: 'var(--font-mono)' } }}
      >
        {code}
      </SyntaxHighlighter>
    </div>
  );
}

export function MarkdownContent({ content, onRunCode }) {
  return (
    <div className="oc-markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          pre: (props) => <CodeBlock {...props} onRunCode={onRunCode} />,
          code: ({ children }) => <code>{children}</code>,
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noopener noreferrer">
              {children}
            </a>
          ),
          table: ({ children }) => (
            <div className="markdown-table">
              <table>{children}</table>
            </div>
          ),
          img: ({ src, alt }) => <img src={src} alt={alt || 'Imagem na resposta'} loading="lazy" />,
        }}
      >
        {content || ''}
      </ReactMarkdown>
    </div>
  );
}

export function ChatMessage({
  message,
  siblingIndex = 0,
  siblingCount = 1,
  onSelectSibling,
  onEdit,
  onRetry,
  streaming = false,
}) {
  const isUser = message.role === 'user';
  const [savedMem, setSavedMem] = useState(false);
  const {
    setCurrentArtifactId,
    setCurrentFragmentId,
    setWorkbenchMode,
    setWorkbenchOpen,
    addFragment,
    runFragment,
  } = useChat();

  const handleRunSnippet = (lang, code) => {
    const isPy = lang === 'python' || lang === 'py';
    const isAx = lang === 'axia' || lang === 'ax';
    const isReact = lang === 'jsx' || lang === 'tsx';
    const template = isPy
      ? 'code-interpreter-v1'
      : isAx
        ? 'axia-local'
        : isReact
          ? 'nextjs-developer'
          : 'html-sandbox';
    const file_path = isPy
      ? 'script.py'
      : isAx
        ? 'main.ax'
        : isReact
          ? 'pages/index.tsx'
          : 'index.html';
    const frag = addFragment({
      title: `Execução ${lang.toUpperCase()}`,
      template,
      file_path,
      code,
    });
    runFragment(frag);
  };

  const handleSaveMemory = async () => {
    try {
      const key = `nota.mako_${Date.now()}`;
      await saveMakoMemory(key, (message.content || '').slice(0, 600));
      setSavedMem(true);
      setTimeout(() => setSavedMem(false), 2500);
    } catch {
      // ignore if offline
    }
  };

  // Render inline Artifact and Fragment clickable cards alongside markdown segments
  const segments = [];
  const pattern = /:::(artifact|fragment)\{id="([^"]+)" title="([^"]+)" type="([^"]+)"\}/g;
  let previous = 0;
  const textContent = message.content || '';
  for (const match of textContent.matchAll(pattern)) {
    if (match.index > previous) {
      segments.push(
        <MarkdownContent
          key={`text-${previous}`}
          content={textContent.slice(previous, match.index)}
          onRunCode={handleRunSnippet}
        />,
      );
    }
    const kind = match[1];
    const itemId = match[2];
    const itemTitle = match[3];
    const itemType = match[4];
    segments.push(
      <button
        key={`${kind}-${match.index}`}
        type="button"
        className="artifact-card"
        onClick={() => {
          if (kind === 'fragment') {
            setCurrentFragmentId(itemId);
            setWorkbenchMode('fragments');
          } else {
            setCurrentArtifactId(itemId);
            setWorkbenchMode('artifacts');
          }
          setWorkbenchOpen(true);
        }}
      >
        <span className="artifact-icon">
          {kind === 'fragment' ? <Terminal size={19} /> : <Code size={19} />}
        </span>
        <span>
          <strong>{itemTitle}</strong>
          <small>
            {kind === 'fragment'
              ? `Live Sandbox (${itemType}) · Clique para abrir`
              : `Artifact (${itemType}) · Clique para visualizar`}
          </small>
        </span>
        <ArrowUpRight size={17} className="text-[var(--accent)]" />
      </button>,
    );
    previous = match.index + match[0].length;
  }
  if (previous < textContent.length || !segments.length) {
    segments.push(
      <MarkdownContent
        key={`text-${previous}`}
        content={textContent.slice(previous)}
        onRunCode={handleRunSnippet}
      />,
    );
  }

  return (
    <article
      className={`oc-message ${isUser ? 'message-user' : 'message-assistant'} ${streaming ? 'is-streaming' : ''}`}
      aria-label={isUser ? 'Sua mensagem' : 'Resposta do Mako'}
    >
      <div className="message-body">
        {!!message.images?.length && (
          <div className="message-images">
            {message.images.map((image, index) => (
              <img key={index} src={image.dataUrl} alt={image.name || 'Imagem anexada'} />
            ))}
          </div>
        )}
        {!!message.metadata?.attachments?.length && (
          <div className="message-files">
            {message.metadata.attachments.map((file, index) => (
              <span key={index}>
                <FileText size={15} className="text-[var(--accent)]" />
                {file.name}
              </span>
            ))}
          </div>
        )}
        {!isUser && message.metadata?.thinking?.trim() && (
          <ThinkingDisplay
            thinking={message.metadata.thinking}
            duration={message.metadata.duration}
            isStreaming={streaming && !textContent.trim()}
          />
        )}
        {isUser ? <p className="user-text">{textContent}</p> : segments}
        {!isUser && !!message.metadata?.searchSources?.length && (
          <CitationDisplay
            sources={message.metadata.searchSources}
            searchQuery={message.metadata.searchQuery}
          />
        )}
      </div>

      {!streaming && (
        <div className="message-actions">
          {!isUser && <img className="response-mark" src="/mako-icon.png" alt="Mako" />}
          {siblingCount > 1 && onSelectSibling && (
            <SiblingSwitch
              siblingIdx={siblingIndex}
              siblingCount={siblingCount}
              setSiblingIdx={onSelectSibling}
            />
          )}
          <CopyButton text={textContent} label="Copiar mensagem" className="icon-button action-copy" />
          {isUser && onEdit && (
            <button
              type="button"
              className="icon-button"
              aria-label="Editar e ramificar mensagem"
              title="Editar e criar nova ramificação"
              onClick={() => onEdit(message)}
            >
              <Pencil size={14} />
            </button>
          )}
          {!isUser && (
            <>
              <button
                type="button"
                className={`icon-button ${savedMem ? 'is-selected' : ''}`}
                aria-label="Salvar na memória do Mako"
                title={savedMem ? 'Salvo na memória DBSP!' : 'Salvar na memória Verbatim-Δ'}
                onClick={handleSaveMemory}
              >
                {savedMem ? <Check size={14} /> : <Bookmark size={14} />}
              </button>
              {onRetry && (
                <button
                  type="button"
                  className="icon-button"
                  aria-label="Regenerar resposta (nova ramificação)"
                  title="Regenerar resposta (nova ramificação)"
                  onClick={() => onRetry(message)}
                >
                  <RefreshCw size={14} />
                </button>
              )}
            </>
          )}
        </div>
      )}
    </article>
  );
}
