/**
 * Unified Mako Workbench (Split-View Right Panel)
 * Hosts both transplanted tool engines inside one resizable workspace:
 *  - Open Artifacts (`src/open-artifacts/components/ArtifactPanel.tsx`)
 *  - E2B Fragments (`src/fragments/components/Preview.tsx`)
 */
import { useEffect, useRef, useState } from 'react';
import { Maximize2, Minimize2, Shapes, Terminal, X } from 'lucide-react';
import { ArtifactPanel } from '@/open-artifacts/components/ArtifactPanel';
import { Preview as FragmentsPreview } from '@/fragments/components/Preview';
import { ExecutionResult } from '@/fragments/lib/types';
import { FragmentSchema } from '@/fragments/lib/schema';
import { TemplateId } from '@/fragments/lib/templates';
import { WindowControls, callWindowBridge } from './WindowControls';

export interface MakoArtifactItem {
  id: string;
  title: string;
  type: string;
  language?: string | null;
  content: string;
  generating?: boolean;
  createdAt?: number;
}

export interface MakoFragmentItem extends Partial<FragmentSchema> {
  id: string;
  title: string;
  template: string;
  file_path: string;
  code: string;
  result?: ExecutionResult;
}

interface MakoWorkbenchProps {
  open: boolean;
  mode: 'artifacts' | 'fragments';
  onModeChange: (next: 'artifacts' | 'fragments') => void;
  onClose: () => void;
  artifacts: MakoArtifactItem[];
  currentArtifactId: string | null;
  onSelectArtifact: (id: string) => void;
  fragments: MakoFragmentItem[];
  currentFragmentId: string | null;
  onSelectFragment: (id: string) => void;
  onRunArtifactInFragments: (artifact: MakoArtifactItem) => void;
  onExecuteFragment: (fragment: MakoFragmentItem) => void;
  onUpdateFragment: (id: string, patch: Partial<MakoFragmentItem>) => void;
  isFragmentRunning: boolean;
  fragmentTab: 'code' | 'fragment';
  onFragmentTabChange: React.Dispatch<React.SetStateAction<'code' | 'fragment'>>;
  isChatLoading: boolean;
}

export function MakoWorkbench({
  open,
  mode,
  onModeChange,
  onClose,
  artifacts,
  currentArtifactId,
  onSelectArtifact,
  fragments,
  currentFragmentId,
  onSelectFragment,
  onRunArtifactInFragments,
  onExecuteFragment,
  onUpdateFragment,
  isFragmentRunning,
  fragmentTab,
  onFragmentTabChange,
  isChatLoading,
}: MakoWorkbenchProps) {
  const [width, setWidth] = useState(540);
  const [dragging, setDragging] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);
  const startXRef = useRef(0);
  const startWRef = useRef(540);

  useEffect(() => {
    if (!dragging) return;
    const onMove = (e: MouseEvent) => {
      const delta = startXRef.current - e.clientX;
      const next = Math.max(360, Math.min(window.innerWidth * 0.72, startWRef.current + delta));
      setWidth(next);
    };
    const onUp = () => setDragging(false);
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
    return () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
  }, [dragging]);

  if (!open) return null;

  const activeArtifact =
    artifacts.find((a) => a.id === currentArtifactId) || artifacts[0] || null;
  const activeFragment =
    fragments.find((f) => f.id === currentFragmentId) || fragments[0] || null;

  return (
    <>
      {!fullscreen && (
        <div
          className={`mako-workbench-resizer ${dragging ? 'is-dragging' : ''}`}
          role="separator"
          aria-orientation="vertical"
          aria-label="Redimensionar Mako Workbench"
          onMouseDown={(e) => {
            startXRef.current = e.clientX;
            startWRef.current = width;
            setDragging(true);
          }}
        />
      )}
      <aside
        className={`mako-workbench ${fullscreen ? 'is-fullscreen' : ''}`}
        style={fullscreen ? undefined : { width: `${width}px` }}
        aria-label="Mako Workbench"
      >
        <div
          className="workbench-topbar window-bar pywebview-drag-region"
          onDoubleClick={(e) => {
            if ((e.target as HTMLElement)?.closest('button, select, input, .no-drag, .win-controls')) return;
            callWindowBridge('alternar_maximizar');
          }}
        >
          <div className="workbench-mode-tabs no-drag" role="tablist" aria-label="Modo do Workbench">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'artifacts'}
              className={mode === 'artifacts' ? 'is-active' : ''}
              onClick={() => onModeChange('artifacts')}
            >
              <Shapes size={14} />
              Artifacts
              {artifacts.length > 0 && (
                <span className="text-[10px] opacity-80">({artifacts.length})</span>
              )}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'fragments'}
              className={mode === 'fragments' ? 'is-active' : ''}
              onClick={() => onModeChange('fragments')}
            >
              <Terminal size={14} />
              Fragments
              {fragments.length > 0 && (
                <span className="text-[10px] opacity-80">({fragments.length})</span>
              )}
            </button>
          </div>

          <div className="flex items-center gap-1 min-w-0 no-drag">
            {mode === 'artifacts' && artifacts.length > 1 && (
              <select
                aria-label="Selecionar versão ou artefato"
                value={activeArtifact?.id || ''}
                onChange={(e) => onSelectArtifact(e.target.value)}
                className="text-xs px-2 py-1 rounded-md bg-[var(--bg-primary)] border border-[var(--border-light)] text-[var(--text-primary)] max-w-[155px]"
              >
                {artifacts.map((a, idx) => (
                  <option key={a.id} value={a.id}>
                    v{artifacts.length - idx} · {a.title}
                  </option>
                ))}
              </select>
            )}
            {mode === 'fragments' && fragments.length > 1 && (
              <select
                aria-label="Selecionar fragmento"
                value={activeFragment?.id || ''}
                onChange={(e) => onSelectFragment(e.target.value)}
                className="text-xs px-2 py-1 rounded-md bg-[var(--bg-primary)] border border-[var(--border-light)] text-[var(--text-primary)] max-w-[155px]"
              >
                {fragments.map((f, idx) => (
                  <option key={f.id} value={f.id}>
                    #{fragments.length - idx} · {f.title}
                  </option>
                ))}
              </select>
            )}
            <button
              type="button"
              className="icon-button"
              title={fullscreen ? 'Sair da tela cheia' : 'Tela cheia'}
              aria-label={fullscreen ? 'Sair da tela cheia' : 'Tela cheia'}
              onClick={() => setFullscreen((v) => !v)}
            >
              {fullscreen ? <Minimize2 size={15} /> : <Maximize2 size={15} />}
            </button>
            <button
              type="button"
              className="icon-button"
              title="Fechar Workbench"
              aria-label="Fechar Workbench"
              onClick={() => {
                setFullscreen(false);
                onClose();
              }}
            >
              <X size={16} />
            </button>
            <WindowControls />
          </div>
        </div>

        <div className="workbench-body">
          {mode === 'artifacts' ? (
            activeArtifact ? (
              <ArtifactPanel
                id={activeArtifact.id}
                type={activeArtifact.type}
                title={activeArtifact.title}
                language={activeArtifact.language || null}
                content={activeArtifact.content}
                generating={Boolean(activeArtifact.generating)}
                onRunInFragments={() => onRunArtifactInFragments(activeArtifact)}
              />
            ) : (
              <div className="flex flex-col items-center justify-center h-full p-8 text-center text-[var(--text-secondary)] gap-3">
                <Shapes className="h-9 w-9 text-[var(--accent)] opacity-80" />
                <h3 className="text-base font-semibold text-[var(--text-primary)] m-0">
                  Painel de Artifacts
                </h3>
                <p className="text-xs max-w-xs m-0 leading-relaxed">
                  Componentes React, páginas HTML, SVGs, diagramas Mermaid e documentos gerados pelo
                  Mako aparecem aqui com prévia ao vivo.
                </p>
              </div>
            )
          ) : (
            <FragmentsPreview
              selectedTab={fragmentTab}
              onSelectedTabChange={onFragmentTabChange}
              isChatLoading={isChatLoading}
              isPreviewLoading={isFragmentRunning}
              fragment={activeFragment || undefined}
              result={activeFragment?.result}
              onExecute={activeFragment ? () => onExecuteFragment(activeFragment) : undefined}
              onTemplateChange={
                activeFragment
                  ? (template: TemplateId) => onUpdateFragment(activeFragment.id, { template })
                  : undefined
              }
              onCodeChange={
                activeFragment
                  ? (code: string) => onUpdateFragment(activeFragment.id, { code })
                  : undefined
              }
            />
          )}
        </div>
      </aside>
    </>
  );
}
