/**
 * Real SSE chat streaming & session adapter for Mako's `/api/chat/stream` + `/api/chat/cancel`.
 */
import { makoPost } from './client';

export interface MakoStageEvent {
  etapa: string;
  detalhe: string;
  kind?: string;
  seq?: number;
  ts?: number;
}

export interface MakoSourceItem {
  titulo?: string;
  title?: string;
  url: string;
  trecho?: string;
  snippet?: string;
  dominio?: string;
}

export interface MakoStreamCallbacks {
  onStage?: (stage: MakoStageEvent) => void;
  onDelta?: (chunk: string) => void;
  onSources?: (sources: MakoSourceItem[]) => void;
  onArtifact?: (artifact: { titulo: string; linguagem: string; codigo: string }) => void;
  onError?: (err: string) => void;
  onDone?: (payload: any) => void;
}

export interface MakoChatRequest {
  mensagem: string;
  depth?: string;
  web?: boolean;
  incognito?: boolean;
  flags?: string[];
  anexos?: Array<{ nome: string; tipo: string; tamanho: number; conteudo: string }>;
  system_prompt?: string;
  temperatura?: number;
  signal?: AbortSignal;
}

export async function cancelMakoGeneration(): Promise<void> {
  try {
    await makoPost('/api/chat/cancel', {});
  } catch {
    // best-effort cancel
  }
}

export async function streamMakoChat(
  req: MakoChatRequest,
  callbacks: MakoStreamCallbacks,
): Promise<any> {
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      mensagem: req.mensagem,
      depth: req.depth || 'padrao',
      web: req.web !== false,
      incognito: Boolean(req.incognito),
      flags: req.flags || [],
      anexos: req.anexos || [],
      system_prompt: req.system_prompt || '',
      temperatura: req.temperatura,
    }),
    signal: req.signal,
  });

  if (!response.ok || !response.body) {
    const errText = await response.text().catch(() => '');
    throw new Error(errText || `Falha ao iniciar stream (${response.status})`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';
  let currentEvent = 'message';
  let finalPayload: any = null;

  const dispatchEvent = (eventName: string, dataLine: string) => {
    if (!dataLine) return;
    let parsed: any = null;
    try {
      parsed = JSON.parse(dataLine);
    } catch {
      parsed = { raw: dataLine };
    }
    if (eventName === 'stage') {
      callbacks.onStage?.(parsed);
    } else if (eventName === 'delta') {
      const piece = typeof parsed?.delta === 'string' ? parsed.delta : '';
      if (piece) callbacks.onDelta?.(piece);
    } else if (eventName === 'sources') {
      const list = Array.isArray(parsed?.fontes) ? parsed.fontes : [];
      callbacks.onSources?.(list);
    } else if (eventName === 'artifact') {
      callbacks.onArtifact?.(parsed);
    } else if (eventName === 'error') {
      callbacks.onError?.(parsed?.erro || parsed?.error || 'Erro no stream do Mako');
    } else if (eventName === 'done') {
      finalPayload = parsed;
      callbacks.onDone?.(parsed);
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let sepIndex = buffer.indexOf('\n\n');
    while (sepIndex !== -1) {
      const block = buffer.slice(0, sepIndex);
      buffer = buffer.slice(sepIndex + 2);
      currentEvent = 'message';
      const dataLines: string[] = [];
      for (const rawLine of block.split(/\r?\n/)) {
        if (rawLine.startsWith('event:')) {
          currentEvent = rawLine.slice(6).trim();
        } else if (rawLine.startsWith('data:')) {
          dataLines.push(rawLine.slice(5).trim());
        }
      }
      if (dataLines.length) {
        dispatchEvent(currentEvent, dataLines.join('\n'));
      }
      sepIndex = buffer.indexOf('\n\n');
    }
  }

  return finalPayload;
}
