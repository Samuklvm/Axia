/**
 * Adapted from Open-claude (`src/context/ChatContext.jsx`, MIT License)
 * fused with LibreChat branch memory (`src/librechat/branch.ts`),
 * LibreChat presets (`src/librechat/presets.ts`),
 * Open Artifacts + E2B Fragments Workbench state,
 * and Mako's real backend adapter (`src/services/makoAdapter/*`).
 */
import { createContext, useContext, useState, useCallback, useEffect, useMemo } from 'react';
import { branchMemory, resolveActiveBranch } from '@/librechat/branch';
import {
  DEFAULT_MAKO_PRESETS,
  loadSavedPresets,
  savePresets,
} from '@/librechat/presets';
import {
  activateMakoModel,
  buildMakoModelOptions,
  createBackendNewSession,
  deleteBackendSession,
  fetchMakoBootstrap,
  loadBackendSession,
  patchMakoSettings,
  pinBackendSession,
  renameBackendSession,
  setMakoDepth,
  toggleMakoLlmSleep,
} from '@/services/makoAdapter/workspace';
import { executeFragment } from '@/services/makoAdapter/fragments';

const makeChat = (initial = {}) => ({
  id: initial.id || `chat-${crypto.randomUUID()}`,
  backendSessionId: initial.backendSessionId || null,
  title: initial.title || 'Nova conversa',
  pinned: Boolean(initial.pinned),
  artifacts: initial.artifacts || [],
  fragments: initial.fragments || [],
  createdAt: initial.createdAt || Date.now(),
  updatedAt: initial.updatedAt || Date.now(),
  messages: (initial.messages || []).map((m, idx, arr) => ({
    ...m,
    id: m.id || crypto.randomUUID(),
    parentId: m.parentId !== undefined ? m.parentId : idx === 0 ? null : arr[idx - 1].id,
    timestamp: m.timestamp || Date.now(),
  })),
});

const ChatContext = createContext(null);

export function ChatProvider({ children }) {
  const [chats, setChats] = useState(() => {
    try {
      const raw = localStorage.getItem('mako_studio_chats_v2');
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length > 0) {
          return parsed.map((c) => makeChat(c));
        }
      }
    } catch {
      // fallback to clean chat
    }
    return [makeChat()];
  });

  const [currentChatId, setCurrentChatId] = useState(() => {
    const saved = localStorage.getItem('mako_current_chat_id_v2');
    return chats.some((c) => c.id === saved) ? saved : chats[0].id;
  });

  const [isLoading, setIsLoading] = useState(false);
  const [isIncognitoMode, setIsIncognitoMode] = useState(false);
  const [privateChat, setPrivateChat] = useState(() => makeChat({ title: 'Modo anônimo' }));
  const [persistenceError, setPersistenceError] = useState('');

  // Backend live state
  const [backendStatus, setBackendStatus] = useState(null);
  const [backendSettings, setBackendSettings] = useState({});
  const [makoModels, setMakoModels] = useState([]);
  const [selectedModelId, setSelectedModelId] = useState('');
  const [isLoadingModels, setIsLoadingModels] = useState(true);
  const [userName, setUserNameState] = useState(() => localStorage.getItem('mako_user_name') || '');
  const [customSystemPrompt, setCustomSystemPromptState] = useState(
    () => localStorage.getItem('mako_custom_prompt') || '',
  );
  const [effort, setEffortState] = useState('padrao');
  const [temperature, setTemperatureState] = useState(0.45);
  const [ramBudgetMib, setRamBudgetMibState] = useState(1536);

  // LibreChat Presets
  const [presets, setPresets] = useState(() => loadSavedPresets());
  const [activePresetId, setActivePresetId] = useState('mako-balanced');

  // LibreChat Branch memory per conversation
  const [viewedBranchesMap, setViewedBranchesMap] = useState({});

  // Mako Workbench (Open Artifacts + E2B Fragments)
  const [workbenchOpen, setWorkbenchOpen] = useState(false);
  const [workbenchMode, setWorkbenchMode] = useState('artifacts'); // 'artifacts' | 'fragments'
  const [currentArtifactId, setCurrentArtifactId] = useState(null);
  const [currentFragmentId, setCurrentFragmentId] = useState(null);
  const [fragmentTab, setFragmentTab] = useState('code'); // 'code' | 'fragment'
  const [isFragmentRunning, setIsFragmentRunning] = useState(false);

  const currentChat = isIncognitoMode
    ? privateChat
    : chats.find((c) => c.id === currentChatId) || chats[0];

  const viewedBranches = useMemo(() => {
    const cid = currentChat.id;
    return viewedBranchesMap[cid] || branchMemory.read(cid);
  }, [currentChat.id, viewedBranchesMap]);

  const branchView = useMemo(
    () => resolveActiveBranch(currentChat.messages, viewedBranches),
    [currentChat.messages, viewedBranches],
  );

  const messages = useMemo(() => branchView.map((item) => item.message), [branchView]);
  const artifacts = currentChat.artifacts || [];
  const fragments = currentChat.fragments || [];

  const updateCurrentChat = useCallback(
    (updater) => {
      if (isIncognitoMode) {
        setPrivateChat((prev) => updater(prev));
      } else {
        setChats((prev) =>
          prev.map((chat) => (chat.id === currentChatId ? updater(chat) : chat)),
        );
      }
    },
    [currentChatId, isIncognitoMode],
  );

  // Persist local chat cache (never persists incognito)
  useEffect(() => {
    try {
      localStorage.setItem('mako_studio_chats_v2', JSON.stringify(chats.slice(0, 60)));
      localStorage.setItem('mako_current_chat_id_v2', currentChatId);
      setPersistenceError('');
    } catch {
      setPersistenceError('Armazenamento local cheio. Exporte suas conversas.');
    }
  }, [chats, currentChatId]);

  // Bootstrap from real Mako backend
  const refreshBackend = useCallback(async () => {
    setIsLoadingModels(true);
    try {
      const boot = await fetchMakoBootstrap();
      if (boot.status) setBackendStatus(boot.status);
      if (boot.settings) {
        const s = boot.settings.settings || boot.settings;
        setBackendSettings(s);
        if (s.usuario_nome) {
          setUserNameState(s.usuario_nome);
          localStorage.setItem('mako_user_name', s.usuario_nome);
        }
        if (s.profundidade) setEffortState(String(s.profundidade));
        if (typeof s.ram_budget_mib === 'number') setRamBudgetMibState(s.ram_budget_mib);
        if (typeof s.instrucoes === 'string') {
          setCustomSystemPromptState(s.instrucoes);
          localStorage.setItem('mako_custom_prompt', s.instrucoes);
        }
      }
      const { models, activeModelId } = buildMakoModelOptions(boot.settings, boot.modules);
      setMakoModels(models);
      setSelectedModelId((prev) => (prev && models.some((m) => m.id === prev) ? prev : activeModelId));

      // Merge persisted backend conversations into local sidebar list
      const convList = boot.conversations?.conversas || boot.conversations?.sessions || [];
      if (Array.isArray(convList) && convList.length > 0) {
        setChats((prev) => {
          const byBackendId = new Map(
            prev.filter((c) => c.backendSessionId).map((c) => [c.backendSessionId, c]),
          );
          const merged = [...prev];
          for (const item of convList) {
            const sid = String(item?.id || '');
            if (!sid) continue;
            if (!byBackendId.has(sid)) {
              merged.push(
                makeChat({
                  id: `mako-${sid}`,
                  backendSessionId: sid,
                  title: String(item?.titulo || 'Conversa Mako'),
                  pinned: Boolean(item?.fixada),
                  messages: [],
                }),
              );
            }
          }
          return merged;
        });
      }
    } catch {
      // Backend offline fallback handled gracefully
    } finally {
      setIsLoadingModels(false);
    }
  }, []);

  useEffect(() => {
    refreshBackend();
  }, [refreshBackend]);

  // Select a LibreChat branch sibling
  const selectBranchSibling = useCallback(
    (parentKey, siblingId) => {
      const cid = currentChat.id;
      const nextBranches = { ...viewedBranches, [parentKey]: siblingId };
      if (!isIncognitoMode) {
        branchMemory.write(cid, nextBranches);
      }
      setViewedBranchesMap((prev) => ({ ...prev, [cid]: nextBranches }));
    },
    [currentChat.id, isIncognitoMode, viewedBranches],
  );

  // Add message linked into the conversation tree
  const addMessage = useCallback(
    (role, content, metadata = {}, images = [], explicitParentId = undefined) => {
      const id = crypto.randomUUID();
      const parentId =
        explicitParentId !== undefined
          ? explicitParentId
          : messages.length > 0
            ? messages[messages.length - 1].id
            : null;
      const newMessage = {
        id,
        parentId,
        role,
        content,
        timestamp: Date.now(),
        metadata: metadata || {},
        images: images || [],
      };
      updateCurrentChat((chat) => ({
        ...chat,
        title:
          role === 'user' && chat.messages.length === 0
            ? (content || 'Anexo').trim().slice(0, 56)
            : chat.title,
        messages: [...chat.messages, newMessage],
        updatedAt: Date.now(),
      }));
      // Point viewedBranches to the newly added message so it becomes active
      const pKey = parentId ?? '__ROOT__';
      const cid = currentChat.id;
      const nextBranches = { ...viewedBranches, [pKey]: id };
      if (!isIncognitoMode) branchMemory.write(cid, nextBranches);
      setViewedBranchesMap((prev) => ({ ...prev, [cid]: nextBranches }));
      return newMessage;
    },
    [messages, updateCurrentChat, currentChat.id, viewedBranches, isIncognitoMode],
  );

  const setUserName = useCallback(async (name) => {
    setUserNameState(name);
    localStorage.setItem('mako_user_name', name);
    try {
      await patchMakoSettings({ usuario_nome: name });
    } catch {
      // keep local value
    }
  }, []);

  const setCustomSystemPrompt = useCallback(async (prompt) => {
    setCustomSystemPromptState(prompt);
    localStorage.setItem('mako_custom_prompt', prompt);
    try {
      await patchMakoSettings({ instrucoes: prompt });
    } catch {
      // keep local value
    }
  }, []);

  const setEffort = useCallback(async (nextEffort) => {
    setEffortState(nextEffort);
    try {
      await setMakoDepth(nextEffort);
      await patchMakoSettings({ profundidade: nextEffort });
    } catch {
      // keep local value
    }
  }, []);

  const setRamBudgetMib = useCallback(async (mib) => {
    const clamped = Math.max(256, Math.min(1536, Number(mib) || 1536));
    setRamBudgetMibState(clamped);
    try {
      await patchMakoSettings({ ram_budget_mib: clamped });
    } catch {
      // keep local value
    }
  }, []);

  const selectMakoModel = useCallback(
    async (modelId) => {
      const opt = makoModels.find((m) => m.id === modelId);
      if (!opt) return;
      setSelectedModelId(modelId);
      try {
        await activateMakoModel(opt);
        await refreshBackend();
      } catch {
        // surfaced in UI if needed
      }
    },
    [makoModels, refreshBackend],
  );

  const toggleSleep = useCallback(async () => {
    const sleeping = Boolean(backendStatus?.sleeping || backendStatus?.llm?.sleeping);
    try {
      await toggleMakoLlmSleep(!sleeping);
      await refreshBackend();
    } catch {
      // ignore
    }
  }, [backendStatus, refreshBackend]);

  // Preset actions
  const applyPreset = useCallback(
    (preset) => {
      setActivePresetId(preset.presetId);
      if (preset.effort) setEffort(preset.effort);
      if (typeof preset.temperature === 'number') setTemperatureState(preset.temperature);
      if (typeof preset.instructions === 'string') setCustomSystemPrompt(preset.instructions);
    },
    [setEffort, setCustomSystemPrompt],
  );

  const addPreset = useCallback(
    (preset) => {
      const next = [...presets, preset];
      setPresets(next);
      savePresets(next);
      applyPreset(preset);
    },
    [presets, applyPreset],
  );

  const removePreset = useCallback(
    (presetId) => {
      const next = presets.filter((p) => p.presetId !== presetId);
      const safe = next.length ? next : DEFAULT_MAKO_PRESETS;
      setPresets(safe);
      savePresets(safe);
      if (activePresetId === presetId) setActivePresetId(safe[0].presetId);
    },
    [presets, activePresetId],
  );

  // Chat lifecycle
  const createNewChat = useCallback(async () => {
    const fresh = makeChat();
    if (isIncognitoMode) {
      setPrivateChat(makeChat({ title: 'Modo anônimo' }));
    } else {
      setChats((prev) => [fresh, ...prev]);
      setCurrentChatId(fresh.id);
      try {
        await createBackendNewSession();
      } catch {
        // ok offline
      }
    }
    setCurrentArtifactId(null);
    setCurrentFragmentId(null);
    setWorkbenchOpen(false);
  }, [isIncognitoMode]);

  const switchToChat = useCallback(
    async (chatId) => {
      setIsIncognitoMode(false);
      setCurrentChatId(chatId);
      setCurrentArtifactId(null);
      setCurrentFragmentId(null);
      setWorkbenchOpen(false);

      const target = chats.find((c) => c.id === chatId);
      if (target?.backendSessionId && target.messages.length === 0) {
        try {
          const res = await loadBackendSession(target.backendSessionId);
          const rawMsgs = res?.ui?.mensagens || [];
          if (Array.isArray(rawMsgs) && rawMsgs.length > 0) {
            const hydrated = [];
            let prevId = null;
            for (const rm of rawMsgs) {
              const id = crypto.randomUUID();
              hydrated.push({
                id,
                parentId: prevId,
                role: rm.papel === 'usuario' ? 'user' : 'assistant',
                content: String(rm.conteudo || ''),
                timestamp: Date.now(),
                metadata: {},
              });
              prevId = id;
            }
            setChats((prev) =>
              prev.map((c) => (c.id === chatId ? { ...c, messages: hydrated } : c)),
            );
          }
        } catch {
          // keep empty if unavailable
        }
      }
    },
    [chats],
  );

  const deleteChat = useCallback(
    async (chatId) => {
      const target = chats.find((c) => c.id === chatId);
      if (target?.backendSessionId) {
        try {
          await deleteBackendSession(target.backendSessionId);
        } catch {
          // ignore
        }
      }
      if (isIncognitoMode && privateChat.id === chatId) {
        setPrivateChat(makeChat({ title: 'Modo anônimo' }));
        return;
      }
      const remaining = chats.filter((c) => c.id !== chatId);
      const next = remaining.length ? remaining : [makeChat()];
      setChats(next);
      if (chatId === currentChatId) {
        setCurrentChatId(next[0].id);
        setWorkbenchOpen(false);
      }
    },
    [chats, currentChatId, isIncognitoMode, privateChat.id],
  );

  const renameChat = useCallback(
    async (chatId, title) => {
      const trimmed = title.trim().slice(0, 120);
      if (!trimmed) return;
      const target = chats.find((c) => c.id === chatId);
      if (target?.backendSessionId) {
        try {
          await renameBackendSession(target.backendSessionId, trimmed);
        } catch {
          // ignore
        }
      }
      if (isIncognitoMode && privateChat.id === chatId) {
        setPrivateChat((c) => ({ ...c, title: trimmed }));
      } else {
        setChats((prev) => prev.map((c) => (c.id === chatId ? { ...c, title: trimmed } : c)));
      }
    },
    [chats, isIncognitoMode, privateChat.id],
  );

  const togglePinChat = useCallback(
    async (chatId) => {
      const target = chats.find((c) => c.id === chatId);
      if (target?.backendSessionId) {
        try {
          await pinBackendSession(target.backendSessionId);
        } catch {
          // ignore
        }
      }
      setChats((prev) =>
        prev.map((c) => (c.id === chatId ? { ...c, pinned: !c.pinned } : c)),
      );
    },
    [chats],
  );

  const toggleIncognitoMode = useCallback(() => {
    if (!isIncognitoMode) {
      setPrivateChat(makeChat({ title: 'Modo anônimo' }));
    }
    setIsIncognitoMode((prev) => !prev);
    setWorkbenchOpen(false);
  }, [isIncognitoMode]);

  const deleteAllChats = useCallback(() => {
    const fresh = makeChat();
    setChats([fresh]);
    setCurrentChatId(fresh.id);
    setWorkbenchOpen(false);
  }, []);

  // Artifacts management
  const addArtifact = useCallback(
    (artifact) => {
      const item = {
        ...artifact,
        id: artifact.id || `art-${crypto.randomUUID()}`,
        createdAt: Date.now(),
      };
      updateCurrentChat((chat) => ({
        ...chat,
        artifacts: [item, ...(chat.artifacts || []).filter((a) => a.id !== item.id)],
      }));
      setCurrentArtifactId(item.id);
      setWorkbenchMode('artifacts');
      setWorkbenchOpen(true);
      return item.id;
    },
    [updateCurrentChat],
  );

  // Fragments management + real execution
  const addFragment = useCallback(
    (fragment, autoOpen = true) => {
      const item = {
        id: fragment.id || `frag-${crypto.randomUUID()}`,
        title: fragment.title || 'Fragmento Mako',
        template: fragment.template || 'code-interpreter-v1',
        file_path: fragment.file_path || 'script.py',
        code: fragment.code || '',
        description: fragment.description || '',
        result: fragment.result,
      };
      updateCurrentChat((chat) => ({
        ...chat,
        fragments: [item, ...(chat.fragments || []).filter((f) => f.id !== item.id)],
      }));
      setCurrentFragmentId(item.id);
      if (autoOpen) {
        setWorkbenchMode('fragments');
        setWorkbenchOpen(true);
      }
      return item;
    },
    [updateCurrentChat],
  );

  const updateFragment = useCallback(
    (id, patch) => {
      updateCurrentChat((chat) => ({
        ...chat,
        fragments: (chat.fragments || []).map((f) => (f.id === id ? { ...f, ...patch } : f)),
      }));
    },
    [updateCurrentChat],
  );

  const runFragment = useCallback(
    async (frag) => {
      setIsFragmentRunning(true);
      setWorkbenchMode('fragments');
      setWorkbenchOpen(true);
      setCurrentFragmentId(frag.id);
      try {
        const result = await executeFragment({
          template: frag.template,
          code: frag.code,
          file_path: frag.file_path,
          title: frag.title,
        });
        updateFragment(frag.id, { result });
        setFragmentTab('fragment');
        return result;
      } catch (err) {
        const errorResult = {
          sbxId: 'mako-local-err',
          template: frag.template,
          mode: 'local',
          stdout: [],
          stderr: [String(err?.message || err)],
          cellResults: [],
          runtimeError: {
            name: 'ExecutionError',
            value: String(err?.message || err),
            traceback: String(err?.stack || err?.message || ''),
          },
        };
        updateFragment(frag.id, { result: errorResult });
        setFragmentTab('fragment');
        return errorResult;
      } finally {
        setIsFragmentRunning(false);
      }
    },
    [updateFragment],
  );

  const runArtifactInFragments = useCallback(
    (artifact) => {
      const lang = (artifact.language || '').toLowerCase();
      const isPy = lang === 'python' || lang === 'py';
      const isAx = lang === 'axia' || lang === 'ax';
      const isReact =
        artifact.type === 'application/vnd.react' || lang === 'jsx' || lang === 'tsx';
      const template = isPy
        ? 'code-interpreter-v1'
        : isAx
          ? 'axia-local'
          : isReact
            ? 'nextjs-developer'
            : 'html-sandbox';
      const file_path = isPy
        ? 'script.py'
        : isAx
          ? 'main.ax'
          : isReact
            ? 'pages/index.tsx'
            : 'index.html';
      const frag = addFragment({
        title: artifact.title || 'Fragmento',
        template,
        file_path,
        code: artifact.content || '',
      });
      runFragment(frag);
    },
    [addFragment, runFragment],
  );

  const currentModel =
    makoModels.find((m) => m.id === selectedModelId) ||
    makoModels[0] || { id: 'engine:mako_local', name: 'Mako Local', provider: 'Mako Core' };

  return (
    <ChatContext.Provider
      value={{
        chats,
        currentChat,
        currentChatId: currentChat.id,
        messages,
        branchView,
        selectBranchSibling,
        addMessage,
        updateCurrentChat,
        isLoading,
        setIsLoading,
        isIncognitoMode,
        toggleIncognitoMode,
        persistenceError,
        createNewChat,
        switchToChat,
        deleteChat,
        renameChat,
        togglePinChat,
        deleteAllChats,
        // Backend & Models
        backendStatus,
        backendSettings,
        refreshBackend,
        makoModels,
        selectedModelId,
        currentModel,
        selectMakoModel,
        isLoadingModels,
        toggleSleep,
        // Params & LibreChat Presets
        userName,
        setUserName,
        customSystemPrompt,
        setCustomSystemPrompt,
        effort,
        setEffort,
        temperature,
        setTemperature: setTemperatureState,
        ramBudgetMib,
        setRamBudgetMib,
        presets,
        activePresetId,
        applyPreset,
        addPreset,
        removePreset,
        // Workbench (Open Artifacts + E2B Fragments)
        workbenchOpen,
        setWorkbenchOpen,
        workbenchMode,
        setWorkbenchMode,
        artifacts,
        addArtifact,
        currentArtifactId,
        setCurrentArtifactId,
        fragments,
        addFragment,
        updateFragment,
        currentFragmentId,
        setCurrentFragmentId,
        runFragment,
        runArtifactInFragments,
        isFragmentRunning,
        fragmentTab,
        setFragmentTab,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
}

export function useChat() {
  const ctx = useContext(ChatContext);
  if (!ctx) throw new Error('useChat must be used within a ChatProvider');
  return ctx;
}
