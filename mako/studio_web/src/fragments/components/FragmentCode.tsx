/**
 * Adapted from E2B Fragments (`e2b-dev/fragments/components/fragment-code.tsx`, Apache-2.0 License).
 * Preserves multi-file tab switcher, copy, download, and PrismJS CodeView, plus optional inline editing.
 */
import { useEffect, useState } from 'react';
import { Download, FileText } from 'lucide-react';
import { CodeView } from './CodeView';
import { Button } from '@/components/ui/button';
import { CopyButton } from '@/components/ui/copy-button';

export function FragmentCode({
  files,
  onChangeCode,
}: {
  files: { name: string; content: string }[];
  onChangeCode?: (nextCode: string) => void;
}) {
  const [currentFile, setCurrentFile] = useState(files[0]?.name || 'script.py');
  const [editing, setEditing] = useState(false);

  useEffect(() => {
    if (files.length && !files.some((f) => f.name === currentFile)) {
      setCurrentFile(files[0].name);
    }
  }, [files, currentFile]);

  const currentFileContent =
    files.find((file) => file.name === currentFile)?.content ?? files[0]?.content ?? '';

  function download(filename: string, content: string) {
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.style.display = 'none';
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
  }

  const ext = currentFile.split('.').pop() || 'python';
  const prismLang =
    ext === 'py' ? 'python' : ext === 'ax' ? 'javascript' : ext === 'vue' ? 'markup' : ext;

  return (
    <div className="flex flex-col h-full bg-[#0D0E12]">
      <div className="flex items-center px-3 py-1.5 gap-2 border-b border-[var(--border)] bg-[var(--bg-secondary)]">
        <div className="flex flex-1 gap-1.5 overflow-x-auto">
          {files.map((file) => (
            <button
              type="button"
              key={file.name}
              className={`flex gap-1.5 select-none cursor-pointer items-center text-xs px-2.5 py-1 rounded-md border transition ${
                file.name === currentFile
                  ? 'bg-[var(--accent-navy)] border-[var(--accent)]/40 text-[var(--accent)]'
                  : 'border-transparent text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]'
              }`}
              onClick={() => setCurrentFile(file.name)}
            >
              <FileText className="h-3.5 w-3.5" />
              {file.name}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-1">
          {onChangeCode && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setEditing((v) => !v)}
              className="text-xs h-7 px-2"
            >
              {editing ? 'Visualizar' : 'Editar'}
            </Button>
          )}
          <CopyButton content={currentFileContent} className="h-7 w-7 text-[var(--text-secondary)]" />
          <Button
            variant="ghost"
            size="icon"
            className="h-7 w-7 text-[var(--text-secondary)]"
            onClick={() => download(currentFile, currentFileContent)}
            title="Baixar código"
            aria-label="Baixar código"
          >
            <Download className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>
      <div className="flex flex-col flex-1 overflow-auto">
        {editing && onChangeCode ? (
          <textarea
            value={currentFileContent}
            onChange={(e) => onChangeCode(e.target.value)}
            spellCheck={false}
            className="w-full h-full min-h-[240px] p-4 bg-[#0D0E12] text-[#E2E8F0] font-mono text-xs border-0 outline-none resize-none leading-relaxed"
          />
        ) : (
          <CodeView code={currentFileContent} lang={prismLang} />
        )}
      </div>
    </div>
  );
}
