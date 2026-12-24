/**
 * Hybrid E2B / Mako Local Sandbox execution adapter for the transplanted E2B Fragments engine.
 * Calls `POST /api/fragments/execute` on Mako's backend:
 *  - Uses real E2B SDK if `E2B_API_KEY` is configured on the server;
 *  - Falls back cleanly to Mako's local sandbox (Python subprocess, Axia `.ax` runner,
 *    or local HTML/React `srcDoc` preview) so Fragments always work without requiring an external key.
 */
import { makoPost } from './client';
import { ExecutionResult } from '@/fragments/lib/types';

export interface ExecuteFragmentPayload {
  template: string;
  code: string;
  file_path?: string;
  title?: string;
}

export async function executeFragment(
  payload: ExecuteFragmentPayload,
): Promise<ExecutionResult> {
  const res = await makoPost<any>('/api/fragments/execute', payload as any);
  if (res && res.ok === false && !res.runtimeError) {
    throw new Error(res.erro || res.error || 'Falha ao executar fragmento');
  }
  return res as ExecutionResult;
}
