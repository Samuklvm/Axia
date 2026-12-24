import { Dialog } from '../components/Dialog';

const SHORTCUTS = [
  { keys: 'Ctrl + K', label: 'Nova conversa' },
  { keys: 'Ctrl + Shift + F', label: 'Buscar no histórico global' },
  { keys: 'Ctrl + B', label: 'Recolher / expandir barra lateral' },
  { keys: 'Ctrl + Shift + I', label: 'Alternar Modo Anônimo (sem persistência)' },
  { keys: 'Ctrl + /', label: 'Abrir atalhos de teclado' },
  { keys: 'Enter', label: 'Enviar mensagem' },
  { keys: 'Shift + Enter', label: 'Nova linha no compositor' },
  { keys: 'Esc', label: 'Fechar diálogo ou menu' },
];

export function KeyboardShortcutsModal({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  return (
    <Dialog open={open} onClose={onClose} title="Atalhos de Teclado" className="small-dialog">
      <div className="dialog-content">
        <div className="flex flex-col divide-y divide-[var(--border)]">
          {SHORTCUTS.map((item) => (
            <div key={item.keys} className="flex items-center justify-between py-2.5 text-sm">
              <span className="text-[var(--text-secondary)]">{item.label}</span>
              <kbd className="px-2 py-1 text-xs font-mono rounded-md bg-[var(--bg-primary)] border border-[var(--border-light)] text-[var(--accent)]">
                {item.keys}
              </kbd>
            </div>
          ))}
        </div>
      </div>
    </Dialog>
  );
}
