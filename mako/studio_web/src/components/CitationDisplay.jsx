/**
 * Adapted from Open-claude (`src/components/CitationDisplay.jsx`, MIT License).
 */
import { useState } from 'react';
import { ExternalLink, Globe } from 'lucide-react';

function safeHostname(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return url;
  }
}

export function CitationDisplay({ sources, searchQuery }) {
  const [isExpanded, setIsExpanded] = useState(false);

  if (!sources || sources.length === 0) return null;

  return (
    <div className="citations-collapsible">
      <button
        type="button"
        onClick={() => setIsExpanded((v) => !v)}
        className="flex items-center gap-2 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)] w-full text-left"
        aria-expanded={isExpanded}
      >
        <Globe size={14} className="text-[var(--accent)] shrink-0" />
        <span>
          {sources.length} {sources.length === 1 ? 'fonte verificada' : 'fontes verificadas'}
        </span>
        {searchQuery && (
          <span className="text-[var(--text-tertiary)] font-normal truncate">
            · “{searchQuery}”
          </span>
        )}
      </button>

      {isExpanded && (
        <div className="sources-list animate-fade-in">
          {sources.map((source, idx) => (
            <a
              key={`${source.url}-${idx}`}
              href={source.url}
              target="_blank"
              rel="noopener noreferrer"
              className="source-card block"
            >
              <div className="source-header">
                <span className="source-number">{source.id ?? idx + 1}</span>
                <span className="source-title">
                  <span className="truncate">{source.title || source.url}</span>
                  <ExternalLink size={12} className="shrink-0 opacity-70" />
                </span>
              </div>
              {(source.snippet || source.content) && (
                <p className="source-snippet line-clamp-2">{source.snippet || source.content}</p>
              )}
              <div className="text-[11px] text-[var(--text-tertiary)] mt-1">
                {source.domain || safeHostname(source.url)}
              </div>
            </a>
          ))}
        </div>
      )}
    </div>
  );
}

export default CitationDisplay;
