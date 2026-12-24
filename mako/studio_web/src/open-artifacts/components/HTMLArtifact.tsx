/**
 * Adapted from Open Artifacts (`app-open-artifacts/components/artifact/html.tsx`, MIT License).
 * Renders live sandboxed HTML/CSS/JS via `iframe srcDoc` or syntax-highlighted code.
 */
import { useRef } from 'react';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism';

export type Props = {
  code: string;
  mode: 'preview' | 'code';
  reloadKey?: number;
};

function ensureHtmlDocument(raw: string): string {
  const trimmed = (raw || '').trim();
  if (/<!doctype html/i.test(trimmed) || /<html[\s>]/i.test(trimmed)) {
    return trimmed;
  }
  return `<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<style>
  * { box-sizing: border-box; }
  body { margin: 0; padding: 16px; font-family: Inter, system-ui, sans-serif; background: #111214; color: #F3F4F8; }
</style>
</head>
<body>
${trimmed}
</body>
</html>`;
}

export const HTMLArtifact = ({ code, mode, reloadKey = 0 }: Props) => {
  const iframeRef = useRef<HTMLIFrameElement>(null);

  if (mode === 'preview') {
    return (
      <div className="w-full h-full bg-[#111214]">
        <iframe
          key={reloadKey}
          ref={iframeRef}
          title="Prévia HTML do Artefato"
          sandbox="allow-scripts allow-forms allow-modals allow-popups"
          className="w-full h-full border-0 bg-white"
          srcDoc={ensureHtmlDocument(code)}
        />
      </div>
    );
  }

  return (
    <SyntaxHighlighter
      language="html"
      style={vscDarkPlus}
      customStyle={{
        margin: 0,
        borderRadius: 0,
        width: '100%',
        overflow: 'auto',
        height: '100%',
        maxHeight: '100%',
        background: '#0D0E12',
        padding: '16px',
      }}
      codeTagProps={{
        style: {
          fontSize: '0.85rem',
          fontFamily: 'var(--font-mono)',
        },
      }}
    >
      {code}
    </SyntaxHighlighter>
  );
};
