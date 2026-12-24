import { useState } from 'react';
import { Sliders, Save, Trash2, RotateCcw, Sparkles } from 'lucide-react';
import { Dialog } from '../components/Dialog';
import { MakoPreset, DEFAULT_MAKO_PRESETS } from './presets';

const EFFORT_LEVELS: Array<{ id: MakoPreset['effort']; label: string; desc: string }> = [
  { id: 'padrao', label: 'Padrão', desc: 'Auto-adaptativo equilibrado' },
  { id: 'baixo', label: 'Baixo', desc: 'Resposta rápida e direta' },
  { id: 'medio', label: 'Médio', desc: 'Equilibrado com verificação' },
  { id: 'alto', label: 'Alto', desc: 'Análise estruturada em etapas' },
  { id: 'extremo', label: 'Extremo', desc: 'Pesquisa profunda e síntese' },
  { id: 'maximo', label: 'Máximo', desc: 'Raciocínio sem limites + Sheaf-⊢' },
];

interface ParameterDrawerProps {
  open: boolean;
  onClose: () => void;
  presets: MakoPreset[];
  activePresetId: string;
  effort: string;
  temperature: number;
  customSystemPrompt: string;
  onSelectPreset: (preset: MakoPreset) => void;
  onSavePreset: (preset: MakoPreset) => void;
  onDeletePreset: (presetId: string) => void;
  onUpdateParams: (next: {
    effort?: MakoPreset['effort'];
    temperature?: number;
    customSystemPrompt?: string;
  }) => void;
}

/**
 * LibreChat-derived Presets & Model Parameters dialog integrated with Mako's real
 * `/api/depth` and `/api/settings` controls.
 */
export function ParameterDrawer({
  open,
  onClose,
  presets,
  activePresetId,
  effort,
  temperature,
  customSystemPrompt,
  onSelectPreset,
  onSavePreset,
  onDeletePreset,
  onUpdateParams,
}: ParameterDrawerProps) {
  const [presetTitle, setPresetTitle] = useState('');

  const handleSaveCurrent = () => {
    const title = presetTitle.trim() || `Preset ${presets.length + 1}`;
    const next: MakoPreset = {
      presetId: `custom-${Date.now()}`,
      title,
      effort: (effort as MakoPreset['effort']) || 'padrao',
      temperature,
      instructions: customSystemPrompt,
      artifacts: true,
      thinking: true,
    };
    onSavePreset(next);
    setPresetTitle('');
  };

  const isDefault = (id: string) => DEFAULT_MAKO_PRESETS.some((p) => p.presetId === id);

  return (
    <Dialog open={open} onClose={onClose} title="Presets & Parâmetros do Mako">
      <div className="dialog-content">
        <div className="settings-field">
          <label className="flex items-center gap-2">
            <Sparkles size={15} className="text-[var(--accent)]" />
            Presets rápidos
          </label>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {presets.map((preset) => (
              <div
                key={preset.presetId}
                className={`flex items-center justify-between gap-2 px-3 py-2 rounded-lg border transition ${
                  activePresetId === preset.presetId
                    ? 'border-[var(--accent)] bg-[var(--accent-navy)]/50'
                    : 'border-[var(--border)] bg-[var(--bg-primary)] hover:border-[var(--border-light)]'
                }`}
              >
                <button
                  type="button"
                  className="text-left flex-1 min-w-0"
                  onClick={() => onSelectPreset(preset)}
                >
                  <div className="text-sm font-medium truncate">{preset.title}</div>
                  <div className="text-[11px] text-[var(--text-tertiary)]">
                    Esforço: {preset.effort || 'padrao'} · Temp: {preset.temperature ?? 0.45}
                  </div>
                </button>
                {!isDefault(preset.presetId) && (
                  <button
                    type="button"
                    className="icon-button danger-text"
                    title="Remover preset"
                    aria-label={`Remover preset ${preset.title}`}
                    onClick={() => onDeletePreset(preset.presetId)}
                  >
                    <Trash2 size={14} />
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="settings-field">
          <label htmlFor="mako-effort-select">Esforço de Raciocínio (`/api/depth`)</label>
          <select
            id="mako-effort-select"
            value={effort}
            onChange={(e) =>
              onUpdateParams({ effort: e.target.value as MakoPreset['effort'] })
            }
          >
            {EFFORT_LEVELS.map((lvl) => (
              <option key={lvl.id} value={lvl.id}>
                {lvl.label} — {lvl.desc}
              </option>
            ))}
          </select>
        </div>

        <div className="settings-field">
          <div className="flex items-center justify-between mb-1">
            <label htmlFor="mako-temp-range" className="mb-0">
              Temperatura
            </label>
            <span className="text-xs font-mono text-[var(--accent)]">
              {temperature.toFixed(2)}
            </span>
          </div>
          <input
            id="mako-temp-range"
            type="range"
            min="0"
            max="1.2"
            step="0.05"
            value={temperature}
            onChange={(e) => onUpdateParams({ temperature: parseFloat(e.target.value) })}
          />
          <p>Valores menores geram respostas mais determinísticas e precisas; maiores aumentam criatividade.</p>
        </div>

        <div className="settings-field">
          <label htmlFor="mako-sys-prompt">Instruções de Sistema (Custom Instructions)</label>
          <textarea
            id="mako-sys-prompt"
            value={customSystemPrompt}
            onChange={(e) => onUpdateParams({ customSystemPrompt: e.target.value })}
            placeholder="Ex.: Responda sempre em português técnico objetivo com exemplos executáveis."
          />
        </div>

        <div className="settings-row">
          <div className="flex-1">
            <strong>Salvar configuração atual como Preset</strong>
            <input
              className="mt-2"
              value={presetTitle}
              onChange={(e) => setPresetTitle(e.target.value)}
              placeholder="Nome do novo preset…"
              maxLength={48}
            />
          </div>
          <button type="button" className="secondary-button" onClick={handleSaveCurrent}>
            <Save size={15} />
            Salvar preset
          </button>
        </div>

        <div className="dialog-actions">
          <button
            type="button"
            className="secondary-button"
            onClick={() => onSelectPreset(DEFAULT_MAKO_PRESETS[0])}
          >
            <RotateCcw size={14} />
            Restaurar padrão
          </button>
          <button type="button" className="primary-button" onClick={onClose}>
            <Sliders size={14} />
            Aplicar
          </button>
        </div>
      </div>
    </Dialog>
  );
}
