/**
 * Adapted from Open Artifacts (`app-open-artifacts/components/artifact/react.tsx`, MIT License).
 * Replaces external `NEXT_PUBLIC_ARTIFACT_RENDERER_URL` with a self-contained local sandboxed
 * iframe `srcDoc` runner that renders React/JSX components with safe error reporting.
 */
import { useMemo } from 'react';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism';

export type Props = {
  code: string;
  mode: 'preview' | 'code';
  reloadKey?: number;
};

function buildReactSandboxSrcDoc(sourceCode: string): string {
  // Strip ES module imports/exports so component code runs cleanly inside the sandbox
  const cleaned = (sourceCode || '')
    .replace(/^\s*import\s+[\s\S]*?from\s+['"][^'"]+['"];?\s*$/gm, '')
    .replace(/^\s*export\s+default\s+function\s+/m, 'function AppComponent_')
    .replace(/^\s*export\s+default\s+/m, 'const __DefaultExport = ')
    .replace(/^\s*export\s+(?=(const|let|var|function|class)\b)/gm, '');

  const serializedCode = JSON.stringify(cleaned);

  return `<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<script src="https://unpkg.com/react@18/umd/react.production.min.js" crossorigin></script>
<script src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js" crossorigin></script>
<script src="https://unpkg.com/@babel/standalone/babel.min.js" crossorigin></script>
<script src="https://cdn.tailwindcss.com"></script>
<style>
  html, body, #root { margin: 0; min-height: 100%; background: #111214; color: #F3F4F8; font-family: Inter, system-ui, sans-serif; }
  .mako-err { margin: 20px; padding: 16px; border-radius: 10px; border: 1px solid rgba(239,68,68,.4); background: rgba(239,68,68,.12); color: #FECACA; font-family: monospace; font-size: 12px; white-space: pre-wrap; }
</style>
</head>
<body>
<div id="root"></div>
<script>
  const rawSource = ${serializedCode};
  const rootEl = document.getElementById('root');
  function showErr(err) {
    rootEl.innerHTML = '<div class="mako-err"><strong>Erro ao renderizar componente React:</strong>\\n' + String(err && err.message ? err.message : err) + '</div>';
  }
  try {
    if (typeof React === 'undefined' || typeof Babel === 'undefined') {
      rootEl.innerHTML = '<div style="padding:20px;color:#9CA3B8;font-size:13px;">Modo offline: CDN React/Babel indisponível. Alterne para a aba <strong>Código</strong> ou execute no painel <strong>Fragments</strong>.</div>';
    } else {
      const { useState, useEffect, useMemo, useCallback, useRef, useReducer, Fragment } = React;
      const wrapped = rawSource + "\\n;const __Target = (typeof App !== 'undefined' ? App : (typeof __DefaultExport !== 'undefined' ? __DefaultExport : (typeof AppComponent_ !== 'undefined' ? AppComponent_ : null))); if (__Target) { ReactDOM.createRoot(document.getElementById('root')).render(React.createElement(__Target)); } else { document.getElementById('root').innerHTML = '<div style=\\"padding:20px;color:#9CA3B8\\">Defina function App() ou export default para visualizar.</div>'; }";
      const compiled = Babel.transform(wrapped, { presets: ['react', 'typescript'], filename: 'Artifact.tsx' }).code;
      const fn = new Function('React', 'ReactDOM', 'useState', 'useEffect', 'useMemo', 'useCallback', 'useRef', 'useReducer', 'Fragment', compiled);
      fn(React, ReactDOM, useState, useEffect, useMemo, useCallback, useRef, useReducer, Fragment);
    }
  } catch (e) {
    showErr(e);
  }
</script>
</body>
</html>`;
}

export const ReactArtifact = ({ code, mode, reloadKey = 0 }: Props) => {
  const srcDoc = useMemo(() => buildReactSandboxSrcDoc(code), [code]);

  if (mode === 'preview') {
    return (
      <div className="w-full h-full bg-[#111214]">
        <iframe
          key={reloadKey}
          title="Prévia React do Artefato"
          sandbox="allow-scripts allow-forms allow-modals"
          className="w-full h-full border-0"
          srcDoc={srcDoc}
        />
      </div>
    );
  }

  return (
    <SyntaxHighlighter
      language="tsx"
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
