/**
 * Adapted from Open Artifacts (`app-open-artifacts/lib/utils.ts`, MIT License).
 * Preserves the streaming `parseMessage()` state machine for `<artifact>` and `<thinking>`
 * and extends it to also recognize `<antArtifact>`, `<think>`, `◁think▷`, and `<fragment>`
 * emitted by Mako's local/hybrid models.
 */
import { type ClassValue, clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';
import { normalizeArtifactType } from '@/librechat/artifacts';

export const convertFileToBase64 = (file: File): Promise<string> => {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.readAsDataURL(file);
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = (error) => reject(error);
  });
};

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export type ArtifactMessagePartData = {
  generating: boolean;
  id: string | null;
  type: string | null;
  title: string | null;
  content: string;
  language: string | null;
  version?: number;
};

export type FragmentMessagePartData = {
  generating: boolean;
  id: string;
  template: string;
  title: string;
  description: string;
  file_path: string;
  code: string;
  port: number | null;
};

export type MessagePart =
  | { type: 'text'; data: string }
  | { type: 'artifact'; data: ArtifactMessagePartData }
  | { type: 'fragment'; data: FragmentMessagePartData }
  | { type: 'thought'; data: string | null };

export function parseMessage(message: string): MessagePart[] {
  const parts: MessagePart[] = [];
  let currentPart: MessagePart | null = null;
  let closingTagExpected = '';
  let buffer = '';
  let i = 0;

  while (i < message.length) {
    const char = message[i];

    if (char === '<' && !currentPart) {
      const tagEnd = message.indexOf('>', i);
      if (tagEnd === -1) {
        buffer += char;
        i++;
        continue;
      }

      const tag = message.slice(i + 1, tagEnd);
      const tagLower = tag.toLowerCase();

      if (tagLower === 'thinking' || tagLower.startsWith('thinking ') || tagLower === 'think') {
        if (buffer.trim()) {
          parts.push({ type: 'text', data: buffer.trim() });
          buffer = '';
        }
        currentPart = { type: 'thought', data: '' };
        closingTagExpected = tagLower.startsWith('thinking') ? '</thinking>' : '</think>';
        i = tagEnd + 1;
      } else if (tagLower.startsWith('artifact') || tagLower.startsWith('antartifact')) {
        if (buffer.trim()) {
          parts.push({ type: 'text', data: buffer.trim() });
          buffer = '';
        }
        const data: ArtifactMessagePartData = {
          generating: true,
          id: null,
          type: null,
          title: null,
          content: '',
          language: null,
        };
        const attributeRegex = /(\w+)="([^"]*)"/g;
        let match;
        while ((match = attributeRegex.exec(tag)) !== null) {
          const [, key, value] = match;
          if (key === 'identifier' || key === 'id') data.id = value;
          else if (key === 'type') data.type = normalizeArtifactType(value);
          else if (key === 'title') data.title = value;
          else if (key === 'language') data.language = value;
        }
        currentPart = { type: 'artifact', data };
        closingTagExpected = tagLower.startsWith('antartifact') ? '</antArtifact>' : '</artifact>';
        i = tagEnd + 1;
      } else if (tagLower.startsWith('fragment')) {
        if (buffer.trim()) {
          parts.push({ type: 'text', data: buffer.trim() });
          buffer = '';
        }
        const attrs: Record<string, string> = {};
        const attributeRegex = /(\w+)="([^"]*)"/g;
        let match;
        while ((match = attributeRegex.exec(tag)) !== null) {
          attrs[match[1]] = match[2];
        }
        const template = attrs.template || 'code-interpreter-v1';
        const data: FragmentMessagePartData = {
          generating: true,
          id: attrs.id || attrs.identifier || `frag-${i}`,
          template,
          title: attrs.title || 'Fragmento Executável',
          description: attrs.description || '',
          file_path: attrs.file_path || (template === 'code-interpreter-v1' ? 'script.py' : 'index.html'),
          code: '',
          port: attrs.port ? Number(attrs.port) : null,
        };
        currentPart = { type: 'fragment', data };
        closingTagExpected = '</fragment>';
        i = tagEnd + 1;
      } else {
        buffer += char;
        i++;
      }
    } else if (currentPart) {
      const lowerSlice = message.slice(i).toLowerCase();
      const relIdx = lowerSlice.indexOf(closingTagExpected.toLowerCase());
      const closingIndex = relIdx === -1 ? -1 : i + relIdx;

      if (closingIndex !== -1) {
        const content = message.slice(i, closingIndex).trim();
        if (currentPart.type === 'thought') {
          currentPart.data = content;
        } else if (currentPart.type === 'artifact') {
          currentPart.data.content = content;
          currentPart.data.generating = false;
        } else if (currentPart.type === 'fragment') {
          currentPart.data.code = content;
          currentPart.data.generating = false;
        }
        parts.push(currentPart);
        currentPart = null;
        closingTagExpected = '';
        i = closingIndex + closingTagExpected.length;
      } else {
        const remainingContent = message.slice(i).trim();
        if (currentPart.type === 'thought') {
          currentPart.data = remainingContent;
        } else if (currentPart.type === 'artifact') {
          currentPart.data.content = remainingContent;
        } else if (currentPart.type === 'fragment') {
          currentPart.data.code = remainingContent;
        }
        parts.push(currentPart);
        break;
      }
    } else {
      buffer += char;
      i++;
    }
  }

  if (buffer.trim()) {
    parts.push({ type: 'text', data: buffer.trim() });
  }

  return combineTextParts(parts);
}

function combineTextParts(parts: MessagePart[]): MessagePart[] {
  const combinedParts: MessagePart[] = [];
  let currentTextContent = '';

  for (const part of parts) {
    if (part.type === 'text') {
      currentTextContent += (currentTextContent ? '\n\n' : '') + part.data;
    } else {
      if (currentTextContent) {
        combinedParts.push({ type: 'text', data: currentTextContent });
        currentTextContent = '';
      }
      combinedParts.push(part);
    }
  }

  if (currentTextContent) {
    combinedParts.push({ type: 'text', data: currentTextContent });
  }

  return combinedParts;
}
