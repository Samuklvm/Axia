/**
 * Adapted from E2B Fragments (`e2b-dev/fragments/components/preview.tsx`, Apache-2.0 License).
 * Preserves the exact `Code` / `Fragment Preview` tabs, loading indicators, and template
 * controls, wired to Mako's hybrid `/api/fragments/execute` endpoint (E2B SDK or local sandbox).
 */
import { Dispatch, SetStateAction } from 'react';
import { LoaderCircle, Play, TerminalSquare } from 'lucide-react';
import { FragmentCode } from './FragmentCode';
import { FragmentPreview } from './FragmentPreview';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import templates, { TemplateId } from '@/fragments/lib/templates';
import { FragmentSchema } from '@/fragments/lib/schema';
import { ExecutionResult } from '@/fragments/lib/types';

export function Preview({
  selectedTab,
  onSelectedTabChange,
  isChatLoading,
  isPreviewLoading,
  fragment,
  result,
  onExecute,
  onTemplateChange,
  onCodeChange,
}: {
  selectedTab: 'code' | 'fragment';
  onSelectedTabChange: Dispatch<SetStateAction<'code' | 'fragment'>>;
  isChatLoading: boolean;
  isPreviewLoading: boolean;
  fragment?: Partial<FragmentSchema>;
  result?: ExecutionResult;
  onExecute?: () => void;
  onTemplateChange?: (template: TemplateId) => void;
  onCodeChange?: (nextCode: string) => void;
}) {
  if (!fragment) {
    return (
      <div className="flex flex-col items-center justify-center h-full p-8 text-center text-[var(--text-secondary)] gap-3">
        <TerminalSquare className="h-9 w-9 text-[var(--accent)] opacity-80" />
        <h3 className="text-base font-semibold text-[var(--text-primary)] m-0">
          Live Sandbox · Fragments
        </h3>
        <p className="text-xs max-w-xs m-0 leading-relaxed">
          Peça ao Mako para gerar um script Python, código Axia (`.ax`) ou página Web, ou abra um
          Artefato aqui para executar ao vivo.
        </p>
      </div>
    );
  }

  return (
    <div className="h-full w-full flex flex-col bg-[var(--bg-secondary)] overflow-hidden">
      <Tabs
        value={selectedTab}
        onValueChange={(value) => onSelectedTabChange(value as 'code' | 'fragment')}
        className="h-full flex flex-col"
      >
        <div className="w-full px-3 py-2 flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] bg-[var(--bg-secondary)]">
          <div className="flex items-center gap-2 min-w-0">
            <select
              aria-label="Template do Fragmento"
              value={fragment.template || 'code-interpreter-v1'}
              onChange={(e) => onTemplateChange?.(e.target.value as TemplateId)}
              className="text-xs px-2 py-1 rounded-lg bg-[var(--bg-primary)] border border-[var(--border-light)] text-[var(--text-primary)] max-w-[180px]"
            >
              {Object.entries(templates).map(([id, tpl]) => (
                <option key={id} value={id}>
                  {tpl.name}
                </option>
              ))}
            </select>
          </div>

          <TabsList className="h-8">
            <TabsTrigger className="text-xs py-1 px-2.5 gap-1" value="code">
              {isChatLoading && <LoaderCircle strokeWidth={3} className="h-3 w-3 animate-spin" />}
              Código
            </TabsTrigger>
            <TabsTrigger
              disabled={!result && !isPreviewLoading}
              className="text-xs py-1 px-2.5 gap-1"
              value="fragment"
            >
              Prévia / Saída
              {isPreviewLoading && (
                <LoaderCircle strokeWidth={3} className="h-3 w-3 animate-spin" />
              )}
            </TabsTrigger>
          </TabsList>

          {onExecute && (
            <Button
              size="sm"
              variant="default"
              disabled={isPreviewLoading || !fragment.code}
              onClick={onExecute}
              className="h-7 px-2.5 text-xs"
            >
              {isPreviewLoading ? (
                <LoaderCircle className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5" />
              )}
              Executar
            </Button>
          )}
        </div>

        <div className="flex-1 min-h-0 overflow-hidden w-full">
          <TabsContent value="code" className="h-full">
            <FragmentCode
              files={[
                {
                  name: fragment.file_path || 'script.py',
                  content: fragment.code || '',
                },
              ]}
              onChangeCode={onCodeChange}
            />
          </TabsContent>
          <TabsContent value="fragment" className="h-full">
            {result ? (
              <FragmentPreview result={result} />
            ) : (
              <div className="flex items-center justify-center h-full text-xs text-[var(--text-secondary)] gap-2">
                <LoaderCircle className="h-4 w-4 animate-spin text-[var(--accent)]" />
                Executando no sandbox…
              </div>
            )}
          </TabsContent>
        </div>
      </Tabs>
    </div>
  );
}
