/**
 * Adapted from LibreChat (`client/src/utils/artifacts.ts`, MIT License).
 * Preserves LibreChat's artifact MIME normalization, SVG HTML shell wrapper,
 * extension-to-language routing, and safe download filename generation without
 * requiring LibreChat monorepo-only packages.
 */

export const MERMAID_ARTIFACT_TYPE = 'application/vnd.mermaid';

export const TOOL_ARTIFACT_TYPES = {
  HTML: 'text/html',
  REACT: 'application/vnd.react',
  MARKDOWN: 'text/markdown',
  MERMAID: MERMAID_ARTIFACT_TYPE,
  PLAIN_TEXT: 'text/plain',
  CODE: 'application/vnd.code',
  SVG: 'image/svg+xml',
} as const;

export type ToolArtifactType = (typeof TOOL_ARTIFACT_TYPES)[keyof typeof TOOL_ARTIFACT_TYPES];

const lookupOwn = <T>(record: Record<string, T>, key: string): T | undefined =>
  Object.prototype.hasOwnProperty.call(record, key) ? record[key] : undefined;

const ARTIFACT_TYPE_ALIASES: Record<string, string> = {
  'application/vnd.ant.react': TOOL_ARTIFACT_TYPES.REACT,
  'application/react': TOOL_ARTIFACT_TYPES.REACT,
  'application/vnd.code-html': TOOL_ARTIFACT_TYPES.HTML,
  'application/code': TOOL_ARTIFACT_TYPES.CODE,
  'application/vnd.ant.code': TOOL_ARTIFACT_TYPES.CODE,
  'application/vnd.ant.mermaid': TOOL_ARTIFACT_TYPES.MERMAID,
  'text/md': TOOL_ARTIFACT_TYPES.MARKDOWN,
  'image/svg': TOOL_ARTIFACT_TYPES.SVG,
  react: TOOL_ARTIFACT_TYPES.REACT,
  jsx: TOOL_ARTIFACT_TYPES.REACT,
  tsx: TOOL_ARTIFACT_TYPES.REACT,
  html: TOOL_ARTIFACT_TYPES.HTML,
  markdown: TOOL_ARTIFACT_TYPES.MARKDOWN,
  research_paper: TOOL_ARTIFACT_TYPES.MARKDOWN,
  md: TOOL_ARTIFACT_TYPES.MARKDOWN,
  mermaid: TOOL_ARTIFACT_TYPES.MERMAID,
  svg: TOOL_ARTIFACT_TYPES.SVG,
  code: TOOL_ARTIFACT_TYPES.CODE,
};

const CANONICAL_ARTIFACT_TYPES: ReadonlySet<string> = new Set<string>(
  Object.values(TOOL_ARTIFACT_TYPES),
);

export function normalizeArtifactType(type: string | null | undefined): string {
  if (!type) return TOOL_ARTIFACT_TYPES.CODE;
  const key = type.trim().toLowerCase();
  return lookupOwn(ARTIFACT_TYPE_ALIASES, key) ?? (CANONICAL_ARTIFACT_TYPES.has(key) ? key : type);
}

const artifactFilenameMap: Record<string, string> = {
  'application/vnd.react': 'App.tsx',
  'text/html': 'index.html',
  'image/svg+xml': 'graphic.svg',
  'application/vnd.mermaid': 'diagram.mmd',
  'text/markdown': 'document.md',
  'text/plain': 'notes.txt',
  default: 'artifact.txt',
};

export const CODE_EXTENSION_TO_LANGUAGE: Record<string, string> = {
  ax: 'axia',
  js: 'javascript',
  mjs: 'javascript',
  cjs: 'javascript',
  ts: 'typescript',
  jsx: 'jsx',
  tsx: 'tsx',
  py: 'python',
  rb: 'ruby',
  php: 'php',
  go: 'go',
  rs: 'rust',
  c: 'c',
  h: 'c',
  cpp: 'cpp',
  cs: 'csharp',
  java: 'java',
  kt: 'kotlin',
  sh: 'bash',
  ps1: 'powershell',
  sql: 'sql',
  html: 'html',
  css: 'css',
  json: 'json',
  yaml: 'yaml',
  yml: 'yaml',
  md: 'markdown',
  svg: 'svg',
  wgsl: 'wgsl',
};

const LANGUAGE_TO_EXTENSION: Record<string, string> = {
  axia: 'ax',
  javascript: 'js',
  typescript: 'ts',
  jsx: 'jsx',
  tsx: 'tsx',
  python: 'py',
  rust: 'rs',
  bash: 'sh',
  powershell: 'ps1',
  markdown: 'md',
  html: 'html',
  css: 'css',
  json: 'json',
  svg: 'svg',
  mermaid: 'mmd',
  sql: 'sql',
  c: 'c',
  cpp: 'cpp',
};

export function isSvgArtifactType(type: string | null | undefined): boolean {
  return normalizeArtifactType(type) === TOOL_ARTIFACT_TYPES.SVG;
}

export function isCodeOnlyArtifact(type: string | null | undefined): boolean {
  return normalizeArtifactType(type) === TOOL_ARTIFACT_TYPES.CODE;
}

export function supportsLivePreview(type: string | null | undefined): boolean {
  const norm = normalizeArtifactType(type);
  return (
    norm === TOOL_ARTIFACT_TYPES.HTML ||
    norm === TOOL_ARTIFACT_TYPES.REACT ||
    norm === TOOL_ARTIFACT_TYPES.SVG ||
    norm === TOOL_ARTIFACT_TYPES.MERMAID ||
    norm === TOOL_ARTIFACT_TYPES.MARKDOWN
  );
}

export function getArtifactFilename(type: string, language?: string | null): string {
  const norm = normalizeArtifactType(type);
  if (norm === TOOL_ARTIFACT_TYPES.CODE && language) {
    const ext = LANGUAGE_TO_EXTENSION[language.toLowerCase()] || language.toLowerCase();
    return `code.${ext}`;
  }
  return artifactFilenameMap[norm] ?? artifactFilenameMap.default;
}

export function getArtifactDownloadFilename(
  title: string | null | undefined,
  type: string,
  language?: string | null,
): string {
  const fallback = getArtifactFilename(type, language);
  const ext = fallback.slice(fallback.lastIndexOf('.'));
  const cleanTitle = (title || '')
    .trim()
    .replace(/[<>:"/\\|?*\x00-\x1F]+/g, '_')
    .replace(/\s+/g, '_')
    .slice(0, 64);
  if (!cleanTitle) return fallback;
  return cleanTitle.toLowerCase().endsWith(ext.toLowerCase()) ? cleanTitle : `${cleanTitle}${ext}`;
}

/**
 * LibreChat SVG HTML shell: wraps bare `<svg>` inside a centered responsive HTML preview.
 */
export function getSvgFiles(content: string): { 'index.svg': string; 'index.html': string } {
  const svg = content.replace(/^\uFEFF?\s*<\?xml\b[^?]*\?>\s*/i, '');
  return {
    'index.svg': content,
    'index.html': `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<style>
html,body{margin:0;height:100%;background:#111214;display:grid;place-items:center;overflow:auto;padding:16px;box-sizing:border-box}
body>svg{display:block;max-width:100%;max-height:100%;width:auto;height:auto}
</style>
</head>
<body>
${svg}
</body>
</html>`,
  };
}

export function artifactFormatLabel(type: string | null | undefined, language?: string | null): string {
  const norm = normalizeArtifactType(type);
  switch (norm) {
    case TOOL_ARTIFACT_TYPES.HTML:
      return 'HTML Interativo';
    case TOOL_ARTIFACT_TYPES.REACT:
      return 'Componente React';
    case TOOL_ARTIFACT_TYPES.SVG:
      return 'Gráfico SVG';
    case TOOL_ARTIFACT_TYPES.MERMAID:
      return 'Diagrama Mermaid';
    case TOOL_ARTIFACT_TYPES.MARKDOWN:
      return 'Documento Markdown';
    case TOOL_ARTIFACT_TYPES.CODE:
      return language ? `Código · ${language.toUpperCase()}` : 'Código';
    default:
      return 'Artefato';
  }
}
