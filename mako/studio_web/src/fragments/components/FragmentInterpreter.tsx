/**
 * Adapted from E2B Fragments (`e2b-dev/fragments/components/fragment-interpreter.tsx`, Apache-2.0 License).
 * Replaces `next/image` with native `<img>` for Vite compatibility and themes logs for Mako Studio.
 */
import { Alert, AlertTitle, AlertDescription } from '@/components/ui/alert';
import { ExecutionResultInterpreter } from '@/fragments/lib/types';
import { Terminal, CheckCircle2 } from 'lucide-react';

function LogsOutput({
  stdout,
  stderr,
}: {
  stdout: string[];
  stderr: string[];
}) {
  if (stdout.length === 0 && stderr.length === 0) return null;

  return (
    <div className="w-full flex-1 overflow-y-auto flex flex-col items-start justify-start space-y-1.5 p-4 bg-[#0D0E12] font-mono">
      {stdout &&
        stdout.length > 0 &&
        stdout.map((out: string, index: number) => (
          <pre
            key={`out-${index}`}
            className="text-xs text-[#E2E8F0] whitespace-pre-wrap break-words m-0 w-full"
          >
            {out}
          </pre>
        ))}
      {stderr &&
        stderr.length > 0 &&
        stderr.map((err: string, index: number) => (
          <pre
            key={`err-${index}`}
            className="text-xs text-red-400 whitespace-pre-wrap break-words m-0 w-full"
          >
            {err}
          </pre>
        ))}
    </div>
  );
}

export function FragmentInterpreter({
  result,
}: {
  result: ExecutionResultInterpreter;
}) {
  const { cellResults = [], stdout = [], stderr = [], runtimeError } = result;

  if (runtimeError) {
    const { name, value, traceback } = runtimeError;
    return (
      <div className="p-4 h-full overflow-auto bg-[#0D0E12]">
        <Alert variant="destructive">
          <AlertTitle>
            <Terminal className="h-4 w-4" />
            {name}: {value}
          </AlertTitle>
          <AlertDescription className="font-mono whitespace-pre-wrap mt-2">
            {traceback}
          </AlertDescription>
        </Alert>
      </div>
    );
  }

  if (cellResults.length > 0 && cellResults[0].png) {
    const imgInBase64 = cellResults[0].png;
    return (
      <div className="flex flex-col h-full bg-[#0D0E12]">
        <div className="w-full flex-1 p-4 flex items-center justify-center border-b border-[var(--border)] overflow-auto">
          <img
            src={`data:image/png;base64,${imgInBase64}`}
            alt="Resultado visual da execução"
            className="max-w-full max-h-full rounded-lg border border-[var(--border)]"
          />
        </div>
        <LogsOutput stdout={stdout} stderr={stderr} />
      </div>
    );
  }

  if (stdout.length > 0 || stderr.length > 0) {
    return (
      <div className="flex flex-col h-full bg-[#0D0E12]">
        <div className="px-4 py-2 border-b border-[var(--border)] bg-[var(--bg-secondary)] flex items-center justify-between text-xs text-[var(--text-secondary)]">
          <span className="inline-flex items-center gap-1.5">
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
            Saída do interpretador ({result.mode === 'e2b' ? 'E2B Cloud' : 'Mako Sandbox'})
          </span>
          {typeof result.durationMs === 'number' && (
            <span className="font-mono text-[11px]">{result.durationMs} ms</span>
          )}
        </div>
        <LogsOutput stdout={stdout} stderr={stderr} />
      </div>
    );
  }

  return (
    <div className="p-6 text-xs text-[var(--text-tertiary)] bg-[#0D0E12] h-full">
      Execução concluída sem saída no stdout/stderr.
    </div>
  );
}
