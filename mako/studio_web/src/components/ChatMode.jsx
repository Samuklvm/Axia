/**
 * Adapted from Open-claude (`src/components/ChatMode.jsx`, MIT License)
 * wired 100% to Mako's real `/api/chat/stream` SSE backend, Open Artifacts parser,
 * E2B Fragments auto-execution, and LibreChat tree branching (edit / regenerate).
 */
import { useState, useRef, useEffect } from 'react';
import { useChat } from '../context/ChatContext';
import { ChatWorkspace } from './ChatWorkspace';
import { extractArtifact, normalizeArtifactFences } from '../lib/chat-ui';
import { parseMessage } from '@/open-artifacts/lib/parseArtifactMessage';
import { cancelMakoGeneration, streamMakoChat } from '@/services/makoAdapter/chat';

function separateThinkingAndResponse(rawThinking, rawResponse) {
  let thinking = rawThinking || '';
  let response = rawResponse || '';

  const tagPatterns = [
    { open: /<think>/i, close: /<\/think>/i },
    { open: /<thinking>/i, close: /<\/thinking>/i },
    { open: /◁think▷/i, close: /◁\/think▷/i },
  ];

  for (const { open, close } of tagPatterns) {
    if (open.test(response)) {
      if (close.test(response)) {
        const parts = response.split(close);
        const match = parts[0].split(open)[1];
        if (match?.trim()) {
          thinking += (thinking ? '\n\n' : '') + match.trim();
        }
        response = parts.slice(1).join('').trim();
      } else {
        const match = response.split(open)[1];
        if (match?.trim()) {
          thinking += (thinking ? '\n\n' : '') + match.trim();
          response = '';
        }
      }
    }
  }

  response = response
    .replace(/<\/?think>/gi, '')
    .replace(/<\/?thinking>/gi, '')
    .replace(/◁\/?think▷/gi, '')
    .trim();

  return { thinking, response };
}

function ChatMode() {
  const {
    messages,
    addMessage,
    updateCurrentChat,
    isLoading,
    setIsLoading,
    currentModel,
    effort,
    temperature,
    customSystemPrompt,
    isIncognitoMode,
    addArtifact,
    addFragment,
    runFragment,
    createNewChat,
    refreshBackend,
  } = useChat();

  const [input, setInput] = useState('');
  const [isSearchEnabled, setIsSearchEnabled] = useState(true);
  const [isStudyEnabled, setIsStudyEnabled] = useState(false);
  const [isArtifactsEnabled, setIsArtifactsEnabled] = useState(
    () => localStorage.getItem('mako_artifacts_enabled') !== 'false',
  );
  const [streamingMessage, setStreamingMessage] = useState('');
  const [streamingThinking, setStreamingThinking] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [toolActivity, setToolActivity] = useState('');
  const [selectedImage, setSelectedImage] = useState(null);
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [composerError, setComposerError] = useState('');

  const thinkingStartTime = useRef(null);
  const abortControllerRef = useRef(null);

  const toggleArtifacts = () => {
    setIsArtifactsEnabled((prev) => {
      const next = !prev;
      localStorage.setItem('mako_artifacts_enabled', String(next));
      return next;
    });
  };

  const stopGeneration = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    cancelMakoGeneration();
    setIsStreaming(false);
    setStreamingMessage('');
    setStreamingThinking('');
    setIsLoading(false);
    setToolActivity('');
  };

  useEffect(() => () => abortControllerRef.current?.abort(), []);

  const handlePaste = (e) => {
    if (isLoading) return;
    const items = e.clipboardData?.items;
    if (!items) return;
    for (const item of items) {
      if (item.type.startsWith('image/')) {
        const file = item.getAsFile();
        if (file) {
          const reader = new FileReader();
          reader.onloadend = () => setSelectedImage(reader.result);
          reader.readAsDataURL(file);
          e.preventDefault();
          break;
        }
      }
    }
  };

  const sendToBackend = async ({
    promptText,
    userParentId,
    skipUserAppend = false,
    assistantParentId = undefined,
    imageToSend = null,
    filesToSend = [],
  }) => {
    const controller = new AbortController();
    abortControllerRef.current = controller;
    setComposerError('');
    setStreamingMessage('');
    setStreamingThinking('');
    setToolActivity('Conectando ao núcleo Mako…');
    setIsLoading(true);
    setIsStreaming(true);
    thinkingStartTime.current = Date.now();

    let parentForAssistant = assistantParentId;
    if (!skipUserAppend) {
      const imagesList = imageToSend ? [{ dataUrl: imageToSend }] : [];
      const userMsg = addMessage(
        'user',
        promptText,
        { attachments: filesToSend },
        imagesList,
        userParentId,
      );
      parentForAssistant = userMsg.id;
    }

    let fullResponse = '';
    let stageLines = [];
    let streamedSources = [];
    let backendArtifacts = [];
    let donePayload = null;

    try {
      const effectivePrompt =
        isStudyEnabled && !promptText.trim().startsWith('/deep-research')
          ? `/deep-research ${promptText}`
          : promptText;

      const anexosPayload = filesToSend.map((f) => ({
        nome: f.name,
        tipo: 'text/plain',
        tamanho: f.size || (f.text || '').length,
        conteudo: f.text || '',
      }));

      await streamMakoChat(
        {
          mensagem: effectivePrompt,
          depth: isStudyEnabled ? 'maximo' : effort,
          web: isSearchEnabled,
          incognito: isIncognitoMode,
          flags: isStudyEnabled ? ['pesquisa_profunda'] : [],
          anexos: anexosPayload,
          system_prompt: customSystemPrompt,
          temperatura: temperature,
          signal: controller.signal,
        },
        {
          onStage: (stage) => {
            if (controller.signal.aborted) return;
            const line = stage.detalhe ? `${stage.etapa} — ${stage.detalhe}` : stage.etapa;
            setToolActivity(stage.etapa || 'Pensando…');
            if (line && stageLines[stageLines.length - 1] !== line) {
              stageLines.push(line);
              setStreamingThinking(stageLines.join('\n'));
            }
          },
          onDelta: (chunk) => {
            if (controller.signal.aborted) return;
            fullResponse += chunk;
            setStreamingMessage(fullResponse);
          },
          onSources: (sources) => {
            if (controller.signal.aborted) return;
            streamedSources = sources.map((s) => ({
              title: s.titulo || s.title || s.url,
              url: s.url,
              snippet: s.trecho || s.snippet || '',
              domain: s.dominio || '',
            }));
          },
          onArtifact: (art) => {
            if (controller.signal.aborted) return;
            backendArtifacts.push(art);
          },
          onError: (err) => {
            if (controller.signal.aborted) return;
            setComposerError(String(err));
          },
          onDone: (payload) => {
            donePayload = payload;
          },
        },
      );

      if (controller.signal.aborted) return;

      // Sync backend session id if returned and not incognito
      const respObj = donePayload?.resposta;
      const backendSid = respObj?.sessao_id || respObj?.ui?.sessao_ativa;
      if (backendSid && !isIncognitoMode) {
        updateCurrentChat((chat) => ({
          ...chat,
          backendSessionId: chat.backendSessionId || String(backendSid),
        }));
      }

      if (!fullResponse && typeof respObj?.resposta === 'string') {
        fullResponse = respObj.resposta;
      }

      const duration = thinkingStartTime.current ? Date.now() - thinkingStartTime.current : null;
      const { thinking: parsedThink, response: cleanedText } = separateThinkingAndResponse(
        stageLines.join('\n'),
        fullResponse,
      );

      let finalContent = cleanedText;

      // 1. Parse explicit <artifact> / <fragment> tags using Open Artifacts real parser
      if (isArtifactsEnabled && finalContent) {
        const parts = parseMessage(finalContent);
        const hasStructured = parts.some((p) => p.type === 'artifact' || p.type === 'fragment');
        if (hasStructured) {
          const rebuilt = [];
          for (const part of parts) {
            if (part.type === 'text') {
              rebuilt.push(part.data);
            } else if (part.type === 'artifact') {
              const newId = addArtifact({
                id: part.data.id || undefined,
                title: part.data.title || 'Artefato Mako',
                type: part.data.type || 'text/html',
                language: part.data.language || 'html',
                content: part.data.content,
              });
              rebuilt.push(
                `:::artifact{id="${newId}" title="${(part.data.title || 'Artefato Mako').replace(/"/g, "'")}" type="${part.data.type || 'text/html'}"}`,
              );
            } else if (part.type === 'fragment') {
              const frag = addFragment({
                id: part.data.id,
                title: part.data.title,
                template: part.data.template,
                file_path: part.data.file_path,
                code: part.data.code,
                description: part.data.description,
              });
              rebuilt.push(
                `:::fragment{id="${frag.id}" title="${frag.title.replace(/"/g, "'")}" type="${frag.template}"}`,
              );
              runFragment(frag);
            }
          }
          finalContent = rebuilt.join('\n\n').trim();
        } else {
          // 2. Fallback to Open-claude fenced HTML/JSX/SVG artifact extractor
          const extracted = extractArtifact(finalContent);
          if (extracted?.artifact) {
            const newId = addArtifact(extracted.artifact);
            const marker = `:::artifact{id="${newId}" title="${extracted.artifact.title.replace(/"/g, "'")}" type="${extracted.artifact.type}"}`;
            finalContent = `${extracted.before}\n\n${marker}\n\n${extracted.after}`.trim();
          } else if (backendArtifacts.length > 0) {
            const ba = backendArtifacts[0];
            const lang = (ba.linguagem || 'text').toLowerCase();
            if (['html', 'jsx', 'tsx', 'svg', 'mermaid'].includes(lang)) {
              addArtifact({
                title: ba.titulo || 'Artefato Mako',
                type: lang,
                language: lang,
                content: ba.codigo || '',
              });
            }
          }
        }
      }

      const metadata = {
        modelName: currentModel?.name || 'Mako Local',
        thinking: parsedThink || undefined,
        duration,
        searchSources: streamedSources.length ? streamedSources : undefined,
        searchQuery: streamedSources.length ? promptText : undefined,
      };

      addMessage(
        'assistant',
        finalContent || 'Nenhuma resposta retornada pelo motor local.',
        metadata,
        [],
        parentForAssistant,
      );
      refreshBackend();
    } catch (error) {
      if (error.name === 'AbortError' || controller.signal.aborted) {
        return;
      }
      setComposerError(`Falha na resposta do Mako: ${error.message}`);
    } finally {
      if (abortControllerRef.current === controller) {
        abortControllerRef.current = null;
        setIsLoading(false);
        setIsStreaming(false);
        setStreamingMessage('');
        setStreamingThinking('');
        setToolActivity('');
      }
    }
  };

  const handleSendMessage = async (textOverride) => {
    const draft = typeof textOverride === 'string' ? textOverride : input;
    if ((!draft.trim() && !selectedImage && !selectedFiles.length) || isLoading) return;
    const promptText =
      draft.trim() ||
      (selectedImage ? 'Analise esta imagem anexada.' : 'Analise os arquivos anexados.');
    const img = selectedImage;
    const files = selectedFiles;
    setInput('');
    setSelectedImage(null);
    setSelectedFiles([]);
    await sendToBackend({ promptText, imageToSend: img, filesToSend: files });
  };

  // LibreChat branching: regenerate creates a new sibling assistant response under the same user prompt!
  const handleRetryMessage = async (assistantMessage) => {
    if (isLoading) return;
    const idx = messages.findIndex((m) => m.id === assistantMessage.id);
    if (idx <= 0) return;
    const parentUser = messages[idx - 1];
    if (!parentUser || parentUser.role !== 'user') return;
    await sendToBackend({
      promptText: parentUser.content,
      skipUserAppend: true,
      assistantParentId: parentUser.id,
    });
  };

  // LibreChat branching: editing a user message forks a new branch under that user message's parent!
  const handleEditBranch = async (userMessage, editedText) => {
    if (isLoading || !editedText.trim()) return;
    await sendToBackend({
      promptText: editedText.trim(),
      userParentId: userMessage.parentId ?? null,
    });
  };

  const handleNewChat = () => {
    stopGeneration();
    createNewChat();
  };

  const cleanStreamingMessage = (raw) => {
    if (!raw) return { text: '', artifactInFlight: false };
    let text = normalizeArtifactFences(raw);
    let artifactInFlight = false;
    if (/<(artifact|antArtifact|fragment)\b/i.test(text) && !/<\/(artifact|antArtifact|fragment)>/i.test(text)) {
      artifactInFlight = true;
      text = text.replace(/<(artifact|antArtifact|fragment)[\s\S]*$/i, '').trimEnd();
    }
    return { text, artifactInFlight };
  };

  return (
    <ChatWorkspace
      input={input}
      setInput={setInput}
      onSend={handleSendMessage}
      onRetry={handleRetryMessage}
      onEditBranch={handleEditBranch}
      onStop={stopGeneration}
      onPaste={handlePaste}
      selectedImage={selectedImage}
      setSelectedImage={setSelectedImage}
      selectedFiles={selectedFiles}
      setSelectedFiles={setSelectedFiles}
      busy={isLoading}
      isStreaming={isStreaming}
      streamingMessage={streamingMessage}
      streamingThinking={streamingThinking}
      isSearchEnabled={isSearchEnabled}
      setIsSearchEnabled={setIsSearchEnabled}
      isStudyEnabled={isStudyEnabled}
      setIsStudyEnabled={setIsStudyEnabled}
      isArtifactsEnabled={isArtifactsEnabled}
      toggleArtifacts={toggleArtifacts}
      onNewChat={handleNewChat}
      cleanStreamingMessage={cleanStreamingMessage}
      composerError={composerError}
      setComposerError={setComposerError}
      toolActivity={toolActivity}
    />
  );
}

export default ChatMode;
