import { useEffect, useState } from 'react';
import { Minus, Square, Copy, X } from 'lucide-react';

declare global {
  interface Window {
    pywebview?: {
      api?: {
        minimizar?: () => Promise<string> | string;
        alternar_maximizar?: () => Promise<string> | string;
        fechar?: () => Promise<string> | string;
      };
    };
    janela?: {
      minimizar: () => any;
      alternar_maximizar: () => any;
      fechar: () => any;
    };
  }
}

export function callWindowBridge(name: 'minimizar' | 'alternar_maximizar' | 'fechar') {
  try {
    const api = window.pywebview?.api;
    if (api && typeof api[name] === 'function') {
      return api[name]!();
    }
  } catch {
    // ignore outside desktop host
  }
  return null;
}

export function useDesktopWindow() {
  const [isDesktop, setIsDesktop] = useState<boolean>(() =>
    Boolean(typeof window !== 'undefined' && window.pywebview?.api),
  );
  const [isMaximized, setIsMaximized] = useState(false);

  useEffect(() => {
    window.janela = {
      minimizar: () => callWindowBridge('minimizar'),
      alternar_maximizar: () => callWindowBridge('alternar_maximizar'),
      fechar: () => callWindowBridge('fechar'),
    };

    const check = () => {
      if (window.pywebview?.api) {
        setIsDesktop(true);
        document.body.classList.add('pywebview-host');
        return true;
      }
      return false;
    };

    check();
    window.addEventListener('pywebviewready', check);

    // WebView2 sometimes injects window.pywebview a tick after initial JS execution
    let attempts = 0;
    const timer = window.setInterval(() => {
      attempts += 1;
      if (check() || attempts >= 15) {
        window.clearInterval(timer);
      }
    }, 150);

    return () => {
      window.removeEventListener('pywebviewready', check);
      window.clearInterval(timer);
    };
  }, []);

  const minimize = () => {
    callWindowBridge('minimizar');
  };

  const toggleMaximize = async () => {
    const res = await callWindowBridge('alternar_maximizar');
    if (res === 'maximizada') setIsMaximized(true);
    else if (res === 'restaurada') setIsMaximized(false);
    else setIsMaximized((prev) => !prev);
  };

  const close = () => {
    callWindowBridge('fechar');
  };

  return { isDesktop, isMaximized, minimize, toggleMaximize, close };
}

/**
 * Native frameless window controls (Minimize, Maximize/Restore, Close) for Mako Studio desktop (WebView2 / pywebview).
 * Rendered in the top-right corner whenever running inside the frameless desktop shell.
 */
export function WindowControls() {
  const { isDesktop, isMaximized, minimize, toggleMaximize, close } = useDesktopWindow();

  if (!isDesktop) return null;

  return (
    <div
      id="winControls"
      className="win-controls no-drag"
      role="group"
      aria-label="Controles da janela"
      onMouseDown={(e) => e.stopPropagation()}
    >
      <button
        id="win-min"
        type="button"
        className="win-btn"
        onClick={minimize}
        title="Minimizar"
        aria-label="Minimizar janela"
      >
        <Minus size={14} strokeWidth={1.8} />
      </button>
      <button
        id="win-max"
        type="button"
        className="win-btn"
        onClick={toggleMaximize}
        title={isMaximized ? 'Restaurar' : 'Maximizar'}
        aria-label={isMaximized ? 'Restaurar janela' : 'Maximizar janela'}
      >
        {isMaximized ? (
          <Copy size={12} strokeWidth={1.8} style={{ transform: 'scaleX(-1)' }} />
        ) : (
          <Square size={12} strokeWidth={1.8} />
        )}
      </button>
      <button
        id="win-close"
        type="button"
        className="win-btn win-close"
        onClick={close}
        title="Fechar"
        aria-label="Fechar Mako Studio"
      >
        <X size={15} strokeWidth={1.8} />
      </button>
    </div>
  );
}
