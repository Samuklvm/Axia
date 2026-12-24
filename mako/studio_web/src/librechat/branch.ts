/**
 * Adapted from LibreChat (`client/src/utils/branch.ts`, MIT License).
 * Preserves LibreChat's viewed-branch persistence (`VIEWED_BRANCHES_PREFIX`, `branchMemory`)
 * and adds conversation-tree resolution so Mako Studio supports real message branching,
 * edit-as-new-branch, regenerate-as-sibling, and `< 1 / N >` sibling switching.
 */

export type ViewedBranches = Record<string, string>;

export interface BranchMemory {
  read: (conversationId: string) => ViewedBranches;
  write: (conversationId: string, branches: ViewedBranches) => void;
}

/** Prefix of the branches a conversation was left on, per conversation id. */
export const VIEWED_BRANCHES_PREFIX = 'viewedBranches_';

/** Keeps the viewed branches in this browser: message ids only, never their text. */
export const branchMemory: BranchMemory = {
  read: (conversationId) => {
    try {
      const stored = localStorage.getItem(`${VIEWED_BRANCHES_PREFIX}${conversationId}`);
      return stored ? ((JSON.parse(stored) as ViewedBranches | null) ?? {}) : {};
    } catch {
      return {};
    }
  },
  write: (conversationId, branches) => {
    const key = `${VIEWED_BRANCHES_PREFIX}${conversationId}`;
    try {
      if (Object.keys(branches).length === 0) {
        localStorage.removeItem(key);
        return;
      }
      localStorage.setItem(key, JSON.stringify(branches));
    } catch {
      /** Blocked or full storage must not break the chat. */
    }
  },
};

export interface BranchMessage {
  id: string;
  parentId?: string | null;
  role: 'user' | 'assistant';
  content: string;
  timestamp?: number;
  metadata?: Record<string, any>;
  images?: Array<{ dataUrl: string; name?: string }>;
  [key: string]: any;
}

export interface BranchViewItem<T extends BranchMessage = BranchMessage> {
  message: T;
  siblingIndex: number;
  siblingCount: number;
  siblingIds: string[];
  parentKey: string;
}

/**
 * Resolves the active linear path through a message list that may contain
 * forked/regenerated siblings (`parentId` links), honoring LibreChat's `branchMemory`.
 */
export function resolveActiveBranch<T extends BranchMessage>(
  allMessages: T[],
  viewedBranches: ViewedBranches,
): BranchViewItem<T>[] {
  if (!allMessages.length) return [];

  // Normalize legacy linear messages without parentId into a chain
  const normalized: T[] = [];
  for (let i = 0; i < allMessages.length; i++) {
    const msg = allMessages[i];
    if (msg.parentId !== undefined) {
      normalized.push(msg);
    } else {
      normalized.push({
        ...msg,
        parentId: i === 0 ? null : allMessages[i - 1].id,
      });
    }
  }

  const childrenByParent = new Map<string, T[]>();
  for (const msg of normalized) {
    const pKey = msg.parentId ?? '__ROOT__';
    const arr = childrenByParent.get(pKey) || [];
    arr.push(msg);
    childrenByParent.set(pKey, arr);
  }

  const path: BranchViewItem<T>[] = [];
  const visited = new Set<string>();
  let parentKey = '__ROOT__';

  while (true) {
    const siblings = childrenByParent.get(parentKey);
    if (!siblings || siblings.length === 0) break;

    const preferredId = viewedBranches[parentKey];
    let idx = preferredId ? siblings.findIndex((s) => s.id === preferredId) : -1;
    if (idx === -1) idx = siblings.length - 1; // default to newest branch

    const chosen = siblings[idx];
    if (visited.has(chosen.id)) break;
    visited.add(chosen.id);

    path.push({
      message: chosen,
      siblingIndex: idx,
      siblingCount: siblings.length,
      siblingIds: siblings.map((s) => s.id),
      parentKey,
    });
    parentKey = chosen.id;
  }

  return path;
}
