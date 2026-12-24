/**
 * Adapted from E2B Fragments (`e2b-dev/fragments/lib/types.ts`, Apache-2.0 License).
 * Defines ExecutionError, Result, ExecutionResultInterpreter, and ExecutionResultWeb
 * with hybrid `mode: 'e2b' | 'local'` and `srcDoc` support for local Mako sandbox fallback.
 */

export type ExecutionError = {
  name: string;
  value: string;
  traceback: string;
};

export type CellResult = {
  png?: string;
  jpeg?: string;
  svg?: string;
  html?: string;
  text?: string;
  json?: unknown;
};

type ExecutionResultBase = {
  sbxId: string;
  mode?: 'e2b' | 'local';
  durationMs?: number;
};

export type ExecutionResultInterpreter = ExecutionResultBase & {
  template: string;
  stdout: string[];
  stderr: string[];
  runtimeError?: ExecutionError;
  cellResults: CellResult[];
};

export type ExecutionResultWeb = ExecutionResultBase & {
  template: string;
  url: string;
  srcDoc?: string;
};

export type ExecutionResult = ExecutionResultInterpreter | ExecutionResultWeb;
