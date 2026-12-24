/**
 * Adapted from Open-claude (`src/components/ThinkingDisplay.jsx`, MIT License).
 * Shows Mako's real-time SSE thinking stages & reasoning blocks cleanly in pt-BR.
 */
import { useState, useRef, useEffect, useCallback } from 'react';
import { ChevronRight } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

export function ThinkingDisplay({ thinking, duration, isStreaming = false }) {
  const [isExpanded, setIsExpanded] = useState(isStreaming);
  const scrollContainerRef = useRef(null);
  const isUserScrolledRef = useRef(false);
  const prevThinkingLenRef = useRef(0);
  const wasStreamingRef = useRef(isStreaming);

  useEffect(() => {
    if (isStreaming && thinking && !isExpanded) setIsExpanded(true);
  }, [isStreaming, thinking, isExpanded]);

  useEffect(() => {
    if (wasStreamingRef.current && !isStreaming) setIsExpanded(false);
    wasStreamingRef.current = isStreaming;
  }, [isStreaming]);

  useEffect(() => {
    const container = scrollContainerRef.current;
    if (!container || !isExpanded) return;
    if (thinking && thinking.length > prevThinkingLenRef.current) {
      prevThinkingLenRef.current = thinking.length;
      if (!isUserScrolledRef.current) {
        requestAnimationFrame(() => {
          container.scrollTop = container.scrollHeight;
        });
      }
    }
  }, [thinking, isExpanded]);

  const handleScroll = useCallback(() => {
    const container = scrollContainerRef.current;
    if (!container) return;
    const isAtBottom = container.scrollHeight - container.scrollTop - container.clientHeight < 50;
    isUserScrolledRef.current = !isAtBottom;
  }, []);

  if (!thinking && !isStreaming) return null;

  const seconds = duration ? Math.max(1, Math.round(duration / 1000)) : null;
  const label = isStreaming
    ? 'Pensando em tempo real…'
    : seconds
      ? `Pensou por ${seconds}s · ver etapas`
      : 'Processo de raciocínio';

  return (
    <div className="thinking-panel">
      <button
        type="button"
        onClick={() => setIsExpanded((previous) => !previous)}
        className="thinking-panel-header flex items-center gap-1.5 py-1 px-1.5 text-left cursor-pointer"
        aria-expanded={isExpanded}
      >
        <span
          className="shrink-0 inline-flex transition-transform duration-150"
          style={{ transform: isExpanded ? 'rotate(90deg)' : 'rotate(0deg)' }}
        >
          <ChevronRight size={14} className="thinking-chevron" />
        </span>
        <span className={`thinking-label ${isStreaming ? 'thinking-shimmer' : ''}`}>{label}</span>
      </button>

      {isExpanded && thinking && (
        <div
          ref={scrollContainerRef}
          onScroll={handleScroll}
          className="thinking-scroll-container animate-fade-in"
          role="region"
          aria-label="Raciocínio do Mako"
          aria-live="polite"
        >
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{thinking}</ReactMarkdown>
        </div>
      )}
    </div>
  );
}
