/**
 * Adapted from E2B Fragments (`e2b-dev/fragments/components/fragment-web.tsx`, Apache-2.0 License).
 * Supports both remote E2B URL (`result.url`) and local Mako sandbox `srcDoc` live preview.
 */
import { useState } from 'react';
import { RotateCw, ExternalLink } from 'lucide-react';
import { CopyButton } from '@/components/ui/copy-button';
import { Button } from '@/components/ui/button';
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/components/ui/tooltip';
import { ExecutionResultWeb } from '@/fragments/lib/types';

export function FragmentWeb({ result }: { result: ExecutionResultWeb }) {
  const [iframeKey, setIframeKey] = useState(0);
  if (!result) return null;

  function refreshIframe() {
    setIframeKey((prevKey) => prevKey + 1);
  }

  const isLocalSrcDoc = Boolean(result.srcDoc);
  const displayUrl = result.url || 'mako://local-sandbox/preview';

  return (
    <div className="flex flex-col w-full h-full bg-[#111214]">
      <iframe
        key={iframeKey}
        title="Prévia do Fragmento Web"
        className="h-full w-full flex-1 border-0 bg-white"
        sandbox="allow-forms allow-scripts allow-modals allow-popups"
        loading="lazy"
        {...(isLocalSrcDoc ? { srcDoc: result.srcDoc } : { src: result.url })}
      />
      <div className="p-2 border-t border-[var(--border)] bg-[var(--bg-secondary)]">
        <div className="flex items-center gap-1 bg-[var(--bg-tertiary)] border border-[var(--border)] rounded-xl px-1.5 py-0.5">
          <TooltipProvider>
            <Tooltip delayDuration={0}>
              <TooltipTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 text-[var(--text-secondary)]"
                  onClick={refreshIframe}
                  title="Recarregar sandbox"
                  aria-label="Recarregar sandbox"
                >
                  <RotateCw className="h-3.5 w-3.5" />
                </Button>
              </TooltipTrigger>
              <TooltipContent>Recarregar</TooltipContent>
            </Tooltip>
          </TooltipProvider>
          <span className="text-[var(--text-secondary)] text-xs flex-1 text-ellipsis overflow-hidden whitespace-nowrap font-mono px-1">
            {displayUrl}
          </span>
          <span className="text-[10px] px-2 py-0.5 rounded-full bg-[var(--accent-navy)] text-[var(--accent)] font-medium">
            {result.mode === 'e2b' ? 'E2B Cloud' : 'Mako Sandbox'}
          </span>
          {!isLocalSrcDoc && result.url?.startsWith('http') && (
            <a
              href={result.url}
              target="_blank"
              rel="noopener noreferrer"
              className="p-1.5 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              title="Abrir em nova aba"
            >
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
          <CopyButton
            variant="ghost"
            content={displayUrl}
            className="h-7 w-7 text-[var(--text-secondary)]"
          />
        </div>
      </div>
    </div>
  );
}
