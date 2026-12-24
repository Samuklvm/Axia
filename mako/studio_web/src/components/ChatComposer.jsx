/**
 * Adapted from Open-claude (`src/components/ChatComposer.jsx`, MIT License)
 * fused with LibreChat Presets/Parameters trigger and Mako's real local/hybrid model selector,
 * effort indicator, Study/Deep Research mode, and attachment ingestion.
 */
import { useEffect, useRef, useState } from 'react';
import {
  Plus,
  SlidersHorizontal,
  ChevronDown,
  ArrowUp,
  Square,
  FileText,
  X,
  Globe,
  Shapes,
  Check,
  Image,
  Settings,
  Loader2,
  BookOpen,
  Sliders,
} from 'lucide-react';
import { useChat } from '../context/ChatContext';
import { Menu } from './Menu';
import { validateAttachment } from '../lib/chat-ui';

export function ChatComposer({
  input,
  setInput,
  onSend,
  onStop,
  onPaste,
  selectedImage,
  onImageSelect,
  selectedFiles,
  setSelectedFiles,
  busy,
  empty,
  searchEnabled,
  onToggleSearch,
  studyEnabled,
  onToggleStudy,
  artifactsEnabled,
  onToggleArtifacts,
  onOpenParameters,
  onSettings,
  error,
  setError,
  inputRef,
}) {
  const { makoModels, selectedModelId, currentModel, selectMakoModel, isLoadingModels, effort } =
    useChat();
  const fileRef = useRef(null);
  const [modelQuery, setModelQuery] = useState('');
  const [dragging, setDragging] = useState(false);

  useEffect(() => {
    const field = inputRef.current;
    if (!field) return;
    field.style.height = 'auto';
    field.style.height = `${Math.min(field.scrollHeight, 220)}px`;
  }, [input, inputRef, empty]);

  const addFiles = async (files) => {
    setError('');
    for (const file of Array.from(files)) {
      const issue = validateAttachment(file);
      if (issue) {
        setError(issue);
        continue;
      }
      try {
        if (file.type.startsWith('image/')) {
          const dataUrl = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = () => reject(new Error('Não foi possível ler esta imagem.'));
            reader.readAsDataURL(file);
          });
          onImageSelect(dataUrl);
        } else {
          const text = await file.text();
          setSelectedFiles((previous) => [
            ...previous,
            { id: crypto.randomUUID(), name: file.name, size: file.size, text },
          ]);
        }
      } catch (e) {
        setError(e.message);
      }
    }
    if (fileRef.current) fileRef.current.value = '';
  };

  const filteredModels = makoModels.filter((m) =>
    `${m.name} ${m.provider} ${m.description}`.toLowerCase().includes(modelQuery.toLowerCase()),
  );

  return (
    <div className={`composer-wrap ${empty ? 'composer-empty' : ''}`}>
      <div
        className={`oc-composer ${dragging ? 'is-dragging' : ''}`}
        onDragOver={(event) => {
          event.preventDefault();
          if (!busy) setDragging(true);
        }}
        onDragLeave={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) setDragging(false);
        }}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          if (!busy) addFiles(event.dataTransfer.files);
        }}
      >
        {(selectedImage || selectedFiles.length > 0) && (
          <div className="attachment-previews">
            {selectedImage && (
              <div className="image-attachment">
                <img src={selectedImage} alt="Prévia da imagem anexada" />
                <button aria-label="Remover imagem" onClick={() => onImageSelect(null)}>
                  <X size={13} />
                </button>
              </div>
            )}
            {selectedFiles.map((file) => (
              <div className="file-attachment" key={file.id}>
                <FileText size={19} className="text-[var(--accent)]" />
                <span>
                  <strong>{file.name}</strong>
                  <small>{Math.max(1, Math.round(file.size / 1024))} KB · texto</small>
                </span>
                <button
                  aria-label={`Remover ${file.name}`}
                  onClick={() =>
                    setSelectedFiles((previous) => previous.filter((item) => item.id !== file.id))
                  }
                >
                  <X size={14} />
                </button>
              </div>
            ))}
          </div>
        )}

        <textarea
          ref={inputRef}
          value={input}
          onChange={(event) => {
            setInput(event.target.value);
            if (error) setError('');
          }}
          onPaste={onPaste}
          rows={empty ? 2 : 1}
          placeholder={empty ? 'Como o Mako pode ajudar você hoje?' : 'Responder ao Mako…'}
          aria-label="Mensagem para o Mako Studio"
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              onSend();
            }
          }}
        />

        <div className="composer-toolbar">
          <div className="composer-tools">
            <input
              ref={fileRef}
              className="sr-only"
              tabIndex={-1}
              type="file"
              aria-label="Anexar arquivos"
              multiple
              accept="image/*,.txt,.md,.csv,.json,.js,.jsx,.ts,.tsx,.py,.ax,.html,.css,.xml,.yaml,.yml,.log,.sql,.sh"
              onChange={(event) => addFiles(event.target.files)}
              disabled={busy}
            />
            <Menu
              label="Adicionar anexos"
              placement={empty ? 'bottom' : 'top'}
              disabled={busy}
              trigger={<Plus size={19} />}
            >
              <button role="menuitem" onClick={() => fileRef.current?.click()}>
                <Image size={16} />
                Enviar arquivos ou imagens
              </button>
              <p className="menu-note">
                Arquivos de código, texto e imagens são enviados como contexto estruturado ao Mako.
              </p>
            </Menu>

            <Menu
              label="Ferramentas do compositor"
              placement={empty ? 'bottom' : 'top'}
              disabled={busy}
              trigger={<SlidersHorizontal size={17} />}
            >
              <button
                role="menuitemcheckbox"
                aria-checked={searchEnabled}
                onClick={onToggleSearch}
              >
                <Globe size={16} />
                Pesquisa Web & Chrome
                {searchEnabled && <Check size={15} className="menu-check" />}
              </button>
              <button
                role="menuitemcheckbox"
                aria-checked={studyEnabled}
                onClick={onToggleStudy}
              >
                <BookOpen size={16} />
                Modo Pesquisa Profunda (/deep-research)
                {studyEnabled && <Check size={15} className="menu-check" />}
              </button>
              <button
                role="menuitemcheckbox"
                aria-checked={artifactsEnabled}
                onClick={onToggleArtifacts}
              >
                <Shapes size={16} />
                Artifacts & Fragments automáticos
                {artifactsEnabled && <Check size={15} className="menu-check" />}
              </button>
              <div className="menu-separator" />
              <button role="menuitem" onClick={onOpenParameters}>
                <Sliders size={16} />
                Presets & Parâmetros (Esforço: {effort})
              </button>
            </Menu>

            <button
              type="button"
              className="icon-button"
              onClick={onOpenParameters}
              title={`Presets & Parâmetros (Esforço: ${effort})`}
              aria-label="Presets e parâmetros do modelo"
              disabled={busy}
            >
              <Sliders size={16} />
            </button>

            {searchEnabled && (
              <span className="tool-indicator">
                <Globe size={12} />
                Web
              </span>
            )}
            {studyEnabled && (
              <span className="tool-indicator">
                <BookOpen size={12} />
                Estudo Profundo
              </span>
            )}
          </div>

          <div className="composer-right">
            <Menu
              label="Escolher modelo do Mako"
              className="model-menu"
              placement={empty ? 'bottom' : 'top'}
              align="right"
              disabled={busy}
              trigger={
                <>
                  <span className="model-label">{currentModel?.name || 'Mako Local'}</span>
                  <ChevronDown size={14} />
                </>
              }
            >
              <div className="model-search">
                <input
                  autoFocus
                  placeholder="Filtrar motores e modelos…"
                  aria-label="Filtrar modelos"
                  value={modelQuery}
                  onChange={(event) => setModelQuery(event.target.value)}
                />
              </div>
              <div className="model-options">
                {filteredModels.map((model) => (
                  <button
                    role="menuitemradio"
                    aria-checked={selectedModelId === model.id}
                    key={model.id}
                    onClick={() => {
                      selectMakoModel(model.id);
                      setModelQuery('');
                    }}
                  >
                    <span>
                      <strong>{model.name}</strong>
                      <small>
                        {model.provider} · {model.description}
                      </small>
                    </span>
                    {selectedModelId === model.id && <Check size={16} className="menu-check" />}
                  </button>
                ))}
                {!filteredModels.length && (
                  <p className="menu-note">
                    {isLoadingModels
                      ? 'Carregando motores do Mako…'
                      : 'Nenhum modelo correspondente.'}
                  </p>
                )}
              </div>
              <div className="menu-separator" />
              <button role="menuitem" onClick={onSettings}>
                <Settings size={15} />
                Configurar motores & RAM
                {isLoadingModels && <Loader2 size={14} className="animate-spin ml-auto" />}
              </button>
            </Menu>

            <button
              className={`send-button ${busy ? 'stop-button' : ''}`}
              onClick={busy ? onStop : onSend}
              disabled={!busy && !input.trim() && !selectedImage && selectedFiles.length === 0}
              aria-label={busy ? 'Parar geração' : 'Enviar mensagem'}
              title={busy ? 'Parar geração' : 'Enviar mensagem'}
            >
              {busy ? <Square size={15} fill="currentColor" /> : <ArrowUp size={19} />}
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="composer-error" role="alert">
          <span>{error}</span>
          <button onClick={onSettings}>Configurações</button>
          <button aria-label="Fechar aviso" onClick={() => setError('')}>
            <X size={14} />
          </button>
        </div>
      )}
    </div>
  );
}
