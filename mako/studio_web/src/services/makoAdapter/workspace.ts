/**
 * Real Mako workspace adapter: status, models/brains, settings, memory, sessions,
 * Chrome Exploration (`/api/chrome/*`), Study Mode / Mako Lab (`/api/lab/*`, `/api/knowledge/*`),
 * and in-app updates (`/api/update/*`).
 */
import { makoGet, makoPatch, makoPost } from './client';

export interface MakoModelOption {
  id: string;
  name: string;
  provider: string;
  description: string;
  kind: 'cerebro' | 'engine' | 'reasoner';
  rawName?: string;
  active?: boolean;
}

export async function fetchMakoBootstrap() {
  const [status, settingsRes, modulesRes, convsRes] = await Promise.allSettled([
    makoGet<any>('/api/status'),
    makoGet<any>('/api/settings'),
    makoGet<any>('/api/modules'),
    makoGet<any>('/api/conversations'),
  ]);

  return {
    status: status.status === 'fulfilled' ? status.value : null,
    settings: settingsRes.status === 'fulfilled' ? settingsRes.value : null,
    modules: modulesRes.status === 'fulfilled' ? modulesRes.value : null,
    conversations: convsRes.status === 'fulfilled' ? convsRes.value : null,
  };
}

export function buildMakoModelOptions(
  settingsRes: any,
  modulesRes: any,
): { models: MakoModelOption[]; activeModelId: string } {
  const models: MakoModelOption[] = [];
  const seen = new Set<string>();
  const settings = settingsRes?.settings || settingsRes || {};
  const activeCerebro = String(
    modulesRes?.cerebro_ativo || settings?.cerebro_local_ativo || '',
  );
  const activeMotor = String(settings?.motor_ativo || '');
  const activeModeloLabel = String(settings?.modelo_ativo || '');

  // 1. Local forged brains (.axpkg & .axpkg.manifest.json like Mako obl 1.0)
  const cerebros = Array.isArray(modulesRes?.cerebros_locais)
    ? modulesRes.cerebros_locais
    : [];
  for (const c of cerebros) {
    const rawName = String(c?.nome || '');
    if (!rawName || seen.has(rawName)) continue;
    seen.add(rawName);
    const label = String(c?.rotulo || rawName);
    const isKimi = rawName.endsWith('.axpkg.manifest.json');
    models.push({
      id: `cerebro:${rawName}`,
      name: label,
      provider: isKimi ? 'Mako Local · Kimi-K3.1 Hybrid' : 'Axia Engine · 0-MUL',
      description: isKimi
        ? 'Pesos locais forjados (.axpkg v6.5) · Raciocínio sem limites'
        : `Cartucho .axpkg local (${c?.status || 'pronto'})`,
      kind: 'cerebro',
      rawName,
      active: activeCerebro === rawName || c?.status === 'ativo',
    });
  }

  // 2. Models exposed by /api/settings (Dolphin / Reasoner / Axia Engine)
  const settingsModels = Array.isArray(settingsRes?.modelos) ? settingsRes.modelos : [];
  for (const m of settingsModels) {
    const id = String(m?.id || m?.nome || '');
    const label = String(m?.rotulo || m?.nome || id);
    if (!id || seen.has(id)) continue;
    seen.add(id);
    models.push({
      id: `engine:${id}`,
      name: label,
      provider: 'Mako Core Local',
      description: String(m?.descricao || m?.perfil || 'Motor local configurado no Mako'),
      kind: 'engine',
      rawName: id,
      active:
        activeMotor === id ||
        activeModeloLabel.toLowerCase() === label.toLowerCase(),
    });
  }

  // Ensure at least the default local Mako model is always selectable
  if (models.length === 0) {
    models.push({
      id: 'engine:mako_local',
      name: activeModeloLabel || 'Mako Local',
      provider: 'Mako Core Local',
      description: 'Motor local padrão do Mako Studio',
      kind: 'engine',
      rawName: 'mako_local',
      active: true,
    });
  }

  const active = models.find((m) => m.active) || models[0];
  return { models, activeModelId: active.id };
}

export async function activateMakoModel(option: MakoModelOption) {
  if (option.kind === 'cerebro' && option.rawName) {
    return makoPost('/api/cerebro/ativar', { nome: option.rawName });
  }
  return makoPatch('/api/settings', {
    modelo_ativo: option.name,
    motor_ativo: option.rawName || option.id.replace(/^engine:/, ''),
  });
}

export async function setMakoDepth(depth: string) {
  return makoPost('/api/depth', { depth });
}

export async function patchMakoSettings(patch: Record<string, unknown>) {
  return makoPatch('/api/settings', patch);
}

export async function saveMakoMemory(chave: string, valor: string) {
  return makoPost('/api/save_memory', { chave, valor });
}

export async function fetchMakoState() {
  return makoGet<any>('/api/state');
}

export async function toggleMakoLlmSleep(sleep: boolean) {
  return makoPost(sleep ? '/api/sleep' : '/api/wake', {});
}

// Sessions
export async function createBackendNewSession() {
  return makoPost('/api/new_session', {});
}

export async function loadBackendSession(sessao_id: string) {
  return makoPost('/api/session', { sessao_id });
}

export async function renameBackendSession(sessao_id: string, titulo: string) {
  return makoPost('/api/session/rename', { sessao_id, titulo });
}

export async function pinBackendSession(sessao_id: string) {
  return makoPost('/api/session/pin', { sessao_id });
}

export async function deleteBackendSession(sessao_id: string) {
  return makoPost('/api/session/delete', { sessao_id });
}

// Chrome Exploration (kept per user instruction)
export async function fetchChromeStatus() {
  return makoGet<any>('/api/chrome/status');
}

export async function connectChromeOneClick(url = 'https://www.google.com') {
  return makoPost<any>('/api/chrome/connect', { launch: true, url });
}

export async function toggleChromePause(paused?: boolean) {
  return makoPost<any>('/api/chrome/pause', paused === undefined ? {} : { paused });
}

export async function createChromeShortcut() {
  return makoPost<any>('/api/chrome/shortcut', {});
}

// Study Mode / Mako Lab & Knowledge (kept per user instruction)
export async function fetchStudyStatus() {
  const [research, dossiers, playbooks] = await Promise.allSettled([
    makoGet<any>('/api/research/status'),
    makoGet<any>('/api/knowledge/dossiers'),
    makoGet<any>('/api/knowledge/playbooks'),
  ]);
  return {
    research: research.status === 'fulfilled' ? research.value : null,
    dossiers: dossiers.status === 'fulfilled' ? dossiers.value?.dossiers || [] : [],
    playbooks: playbooks.status === 'fulfilled' ? playbooks.value?.playbooks || [] : [],
  };
}

export async function startStudyMission(command: string, override_duration_s?: number) {
  return makoPost<any>('/api/lab/start', {
    command,
    ...(override_duration_s ? { override_duration_s } : {}),
  });
}

export async function queryStudyKnowledge(query: string, limit = 8) {
  return makoPost<any>('/api/knowledge/query', { query, limit });
}

// One-click In-App Updates
export async function checkMakoUpdate() {
  return makoGet<any>('/api/update/check');
}

export async function applyMakoUpdate() {
  return makoPost<any>('/api/update/apply', {});
}

// Privacy
export async function exportMakoPrivacy() {
  return makoPost<any>('/api/privacy/export', {});
}

export async function clearMakoPrivacy() {
  return makoPost<any>('/api/privacy/clear', {});
}
