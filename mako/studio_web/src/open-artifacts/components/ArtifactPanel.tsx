/**
 * Adapted from Open Artifacts (`app-open-artifacts/components/artifact/index.tsx`, MIT License)
 * enriched with LibreChat SVG shell (`getSvgFiles`), Mermaid live rendering,
 * download, reload, version switching, and direct send-to-Fragments handoff.
 */
import { useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism';
import {
  CheckIcon,
  ClipboardIcon,
  Download,
  Play,
  RotateCw,
  Code2,
  Eye,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardFooter, CardHeader } from '@/components/ui/card';
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { useCopyToClipboard } from '@/open-artifacts/lib/useCopyToClipboard';
import { ArtifactMessagePartData } from '@/open-artifacts/lib/parseArtifactMessage';
import { HTMLArtifact } from './HTMLArtifact';
import { ReactArtifact } from './ReactArtifact';
import {
  TOOL_ARTIFACT_TYPES,
  artifactFormatLabel,
  getArtifactDownloadFilename,
  getSvgFiles,
  normalizeArtifactType,
  supportsLivePreview,
} from '@/librechat/artifacts';

export type ArtifactMode = 'code' | 'preview';

function MermaidPreview({ code }: { code: string }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [svg, setSvg] = useState<string>('');
  const [err, setErr] = useState<string>('');

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const mermaidMod = await import('mermaid');
        const mermaid = mermaidMod.default;
        mermaid.initialize({
          startOnLoad: false,
          theme: 'dark',
          themeVariables: {
            primaryColor: '#07214C',
            primaryTextColor: '#F3F4F8',
            primaryBorderColor: '#7B88FF',
            lineColor: '#7B88FF',
            secondaryColor: '#181A1F',
            tertiaryColor: '#111214',
          },
        });
        const id = `mako-mmd-${Math.random().toString(36).slice(2, 9)}`;
        const rendered = await mermaid.render(id, code || 'graph TD\nA[Mako]-->B[Axia]');
        if (active) {
          setSvg(rendered.svg);
          setErr('');
        }
      } catch (e: any) {
        if (active) {
          setErr(e?.message || 'Erro ao renderizar diagrama Mermaid.');
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [code]);

  if (err) {
    return (
      <div className="p-4 text-xs text-red-300 font-mono whitespace-pre-wrap bg-red-950/20 h-full overflow-auto">
        {err}
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className="w-full h-full overflow-auto p-6 flex items-center justify-center bg-[#111214]"
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  );
}

type Props = ArtifactMessagePartData & {
  onRunInFragments?: () => void;
};

export const ArtifactPanel = ({
  type,
  title,
  language,
  content,
  generating,
  onRunInFragments,
}: Props) => {
  const normType = normalizeArtifactType(type);
  const canPreview = supportsLivePreview(normType);
  const [mode, setMode] = useState<ArtifactMode>(canPreview ? 'preview' : 'code');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    setMode(canPreview ? 'preview' : 'code');
  }, [normType, canPreview, title]);

  const { isCopied, copyToClipboard } = useCopyToClipboard({ timeout: 2000 });

  const onCopy = () => {
    if (isCopied) return;
    copyToClipboard(content || '');
  };

  const onDownload = () => {
    const filename = getArtifactDownloadFilename(title, normType, language);
    const blob = new Blob([content || ''], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  return (
    <Card className="w-full border-none rounded-none flex flex-col h-full max-h-full bg-[var(--bg-secondary)]">
      <CardHeader className="bg-[var(--bg-secondary)] border-b border-[var(--border)] py-2.5 px-4 flex flex-row items-center gap-3 justify-between space-y-0">
        <div className="min-w-0">
          <div className="font-semibold text-sm truncate text-[var(--text-primary)]">
            {title || (generating ? 'Gerando artefato…' : 'Artefato Mako')}
          </div>
          <div className="text-[11px] text-[var(--text-tertiary)]">
            {artifactFormatLabel(normType, language)}
          </div>
        </div>

        <div className="flex gap-2 items-center shrink-0">
          {canPreview && !generating && (
            <Tabs value={mode} onValueChange={(value) => setMode(value as ArtifactMode)}>
              <TabsList>
                <TabsTrigger value="preview" className="gap-1">
                  <Eye className="w-3.5 h-3.5" />
                  Prévia
                </TabsTrigger>
                <TabsTrigger value="code" className="gap-1">
                  <Code2 className="w-3.5 h-3.5" />
                  Código
                </TabsTrigger>
              </TabsList>
            </Tabs>
          )}
          {canPreview && mode === 'preview' && (
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setReloadKey((k) => k + 1)}
              title="Recarregar prévia"
              aria-label="Recarregar prévia"
            >
              <RotateCw className="w-3.5 h-3.5" />
            </Button>
          )}
        </div>
      </CardHeader>

      <CardContent
        id="artifact-content"
        className="p-0 w-full flex-1 min-h-0 overflow-hidden relative bg-[#0D0E12]"
      >
        {normType === TOOL_ARTIFACT_TYPES.HTML && (
          <HTMLArtifact code={content} mode={mode} reloadKey={reloadKey} />
        )}

        {normType === TOOL_ARTIFACT_TYPES.REACT && (
          <ReactArtifact code={content} mode={mode} reloadKey={reloadKey} />
        )}

        {normType === TOOL_ARTIFACT_TYPES.SVG &&
          (mode === 'preview' ? (
            <iframe
              key={reloadKey}
              title="Prévia SVG"
              sandbox="allow-scripts"
              className="w-full h-full border-0 bg-[#111214]"
              srcDoc={getSvgFiles(content)['index.html']}
            />
          ) : (
            <SyntaxHighlighter
              language="xml"
              style={vscDarkPlus}
              customStyle={{ margin: 0, height: '100%', background: '#0D0E12', padding: '16px' }}
            >
              {content}
            </SyntaxHighlighter>
          ))}

        {normType === TOOL_ARTIFACT_TYPES.MERMAID &&
          (mode === 'preview' ? (
            <MermaidPreview code={content} />
          ) : (
            <SyntaxHighlighter
              language="markdown"
              style={vscDarkPlus}
              customStyle={{ margin: 0, height: '100%', background: '#0D0E12', padding: '16px' }}
            >
              {content}
            </SyntaxHighlighter>
          ))}

        {normType === TOOL_ARTIFACT_TYPES.MARKDOWN &&
          (mode === 'preview' ? (
            <div className="h-full overflow-auto p-6 bg-[var(--bg-primary)] text-[var(--text-primary)] oc-markdown">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
            </div>
          ) : (
            <SyntaxHighlighter
              language="markdown"
              style={vscDarkPlus}
              customStyle={{ margin: 0, height: '100%', background: '#0D0E12', padding: '16px' }}
            >
              {content}
            </SyntaxHighlighter>
          ))}

        {normType !== TOOL_ARTIFACT_TYPES.HTML &&
          normType !== TOOL_ARTIFACT_TYPES.REACT &&
          normType !== TOOL_ARTIFACT_TYPES.SVG &&
          normType !== TOOL_ARTIFACT_TYPES.MERMAID &&
          normType !== TOOL_ARTIFACT_TYPES.MARKDOWN && (
            <SyntaxHighlighter
              language={language || 'text'}
              style={vscDarkPlus}
              customStyle={{
                margin: 0,
                height: '100%',
                background: '#0D0E12',
                padding: '16px',
                fontSize: '0.85rem',
              }}
            >
              {content}
            </SyntaxHighlighter>
          )}
      </CardContent>

      <CardFooter className="bg-[var(--bg-secondary)] border-t border-[var(--border)] py-2 px-4 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          {onRunInFragments && (
            <Button variant="outline" size="sm" onClick={onRunInFragments}>
              <Play className="w-3.5 h-3.5 text-[var(--accent)]" />
              Abrir no Fragments
            </Button>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Button onClick={onDownload} size="sm" variant="outline" title="Baixar arquivo">
            <Download className="w-3.5 h-3.5" />
            Baixar
          </Button>
          <Button onClick={onCopy} size="sm" variant="outline" title="Copiar código">
            {isCopied ? (
              <CheckIcon className="w-3.5 h-3.5 text-emerald-400" />
            ) : (
              <ClipboardIcon className="w-3.5 h-3.5" />
            )}
            {isCopied ? 'Copiado' : 'Copiar'}
          </Button>
        </div>
      </CardFooter>
    </Card>
  );
};
