import { ChevronLeft, ChevronRight } from 'lucide-react';

interface SiblingSwitchProps {
  siblingIdx: number;
  siblingCount: number;
  setSiblingIdx: (nextIndex: number) => void;
}

/**
 * LibreChat-derived message branch switcher (`< 1 / 2 >`).
 */
export function SiblingSwitch({
  siblingIdx,
  siblingCount,
  setSiblingIdx,
}: SiblingSwitchProps) {
  if (siblingCount <= 1) return null;

  return (
    <div className="sibling-switch" role="group" aria-label="Versões da mensagem">
      <button
        type="button"
        disabled={siblingIdx <= 0}
        onClick={() => setSiblingIdx(Math.max(0, siblingIdx - 1))}
        aria-label="Versão anterior"
        title="Versão anterior"
      >
        <ChevronLeft size={14} />
      </button>
      <span>
        {siblingIdx + 1} / {siblingCount}
      </span>
      <button
        type="button"
        disabled={siblingIdx >= siblingCount - 1}
        onClick={() => setSiblingIdx(Math.min(siblingCount - 1, siblingIdx + 1))}
        aria-label="Próxima versão"
        title="Próxima versão"
      >
        <ChevronRight size={14} />
      </button>
    </div>
  );
}
