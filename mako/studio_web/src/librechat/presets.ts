/**
 * Adapted from LibreChat (`client/src/utils/presets.ts`, MIT License).
 * Preserves LibreChat's `CLEARABLE_PRESET_FIELDS`, `buildPresetUpdate`, `getPresetTitle`,
 * and `removeUnavailableTools` while adapting types for standalone Vite + Mako Studio.
 */

export interface MakoPluginRef {
  pluginKey: string;
  name?: string;
}

export interface MakoPreset {
  presetId: string;
  title?: string;
  endpointType?: string;
  model?: string;
  modelLabel?: string;
  promptPrefix?: string;
  system?: string;
  instructions?: string;
  temperature?: number;
  top_p?: number;
  max_tokens?: number;
  artifacts?: boolean;
  stream?: boolean;
  thinking?: boolean;
  effort?: 'padrao' | 'baixo' | 'medio' | 'alto' | 'extremo' | 'maximo';
  web_search?: boolean;
  tools?: Array<MakoPluginRef | string>;
  [key: string]: unknown;
}

export type MakoPresetUpdate = Partial<MakoPreset>;

export const CLEARABLE_PRESET_FIELDS: ReadonlyArray<keyof MakoPreset> = [
  'endpointType',
  'model',
  'modelLabel',
  'promptPrefix',
  'system',
  'instructions',
  'temperature',
  'top_p',
  'max_tokens',
  'artifacts',
  'stream',
  'thinking',
  'effort',
  'web_search',
];

export const DEFAULT_MAKO_PRESETS: MakoPreset[] = [
  {
    presetId: 'mako-balanced',
    title: 'Mako Padrão',
    effort: 'padrao',
    temperature: 0.45,
    top_p: 0.9,
    web_search: true,
    artifacts: true,
    thinking: true,
    instructions: '',
  },
  {
    presetId: 'mako-deep-reasoning',
    title: 'Raciocínio Máximo',
    effort: 'maximo',
    temperature: 0.3,
    top_p: 0.9,
    web_search: true,
    artifacts: true,
    thinking: true,
    instructions: 'Pense passo a passo com profundidade máxima e verifique todas as afirmações.',
  },
  {
    presetId: 'mako-code-engineer',
    title: 'Engenharia & Código',
    effort: 'alto',
    temperature: 0.2,
    top_p: 0.9,
    web_search: false,
    artifacts: true,
    thinking: true,
    instructions: 'Priorize código completo, executável, limpo e pronto para Artifacts ou Fragments.',
  },
  {
    presetId: 'mako-study-research',
    title: 'Modo Estudo & Pesquisa',
    effort: 'extremo',
    temperature: 0.35,
    top_p: 0.92,
    web_search: true,
    artifacts: true,
    thinking: true,
    instructions: 'Explique com rigor didático, fontes verificadas, exemplos práticos e resumos claros.',
  },
];

const PRESETS_STORAGE_KEY = 'mako_librechat_presets_v1';

export function loadSavedPresets(): MakoPreset[] {
  try {
    const raw = localStorage.getItem(PRESETS_STORAGE_KEY);
    if (!raw) return DEFAULT_MAKO_PRESETS;
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.length > 0) return parsed;
  } catch {
    // ignore corrupted storage
  }
  return DEFAULT_MAKO_PRESETS;
}

export function savePresets(presets: MakoPreset[]): void {
  try {
    localStorage.setItem(PRESETS_STORAGE_KEY, JSON.stringify(presets));
  } catch {
    // ignore storage quota
  }
}

export function buildPresetUpdate({
  preset,
  previous,
  previousKeys,
}: {
  preset: Partial<MakoPreset>;
  previous?: Partial<MakoPreset> | null;
  previousKeys?: ReadonlySet<string>;
}): MakoPresetUpdate {
  const payload: Record<string, unknown> = { ...preset };

  for (const key of CLEARABLE_PRESET_FIELDS) {
    if (payload[key] === '') {
      delete payload[key];
    }
    const isCleared = payload[key] === undefined;
    const wasSet =
      (previous != null && previous[key] !== undefined && previous[key] !== null) ||
      (previousKeys != null && previousKeys.has(String(key)));

    if (isCleared && wasSet) {
      payload[key] = null;
    }
  }

  return payload as MakoPresetUpdate;
}

export const getPresetTitle = (
  preset: MakoPreset,
  mention?: boolean,
  modelDisplayName?: string,
): string => {
  const { title: presetTitle, model, tools, promptPrefix, modelLabel } = preset;
  const modelInfo = modelDisplayName ?? model ?? '';
  let title = '';
  let label = modelLabel || '';

  if (
    label &&
    presetTitle != null &&
    presetTitle &&
    label.toLowerCase().includes(presetTitle.toLowerCase())
  ) {
    title = `${label}: `;
    label = '';
  } else if (presetTitle != null && presetTitle && presetTitle.trim() !== 'New Chat') {
    title = `${presetTitle}: `;
  }

  if (mention === true) {
    return `${modelInfo}${label ? ` | ${label}` : ''}${
      promptPrefix ? ` | ${promptPrefix}` : ''
    }${
      tools
        ? ` | ${tools.map((t) => (typeof t === 'string' ? t : t.pluginKey)).join(', ')}`
        : ''
    }`;
  }

  return `${title}${modelInfo}${label ? ` (${label})` : ''}`.trim();
};

export const removeUnavailableTools = (
  preset: MakoPreset,
  availableTools: Record<string, MakoPluginRef | undefined>,
): MakoPreset => {
  const newPreset = { ...preset };
  if (newPreset.tools && newPreset.tools.length > 0) {
    newPreset.tools = newPreset.tools
      .filter((tool) => {
        const pluginKey = typeof tool === 'string' ? tool : tool.pluginKey;
        return !!availableTools[pluginKey];
      })
      .map((tool) => (typeof tool === 'string' ? tool : tool.pluginKey));
  }
  return newPreset;
};
