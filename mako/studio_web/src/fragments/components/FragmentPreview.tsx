/**
 * Adapted from E2B Fragments (`e2b-dev/fragments/components/fragment-preview.tsx`, Apache-2.0 License).
 */
import { FragmentInterpreter } from './FragmentInterpreter';
import { FragmentWeb } from './FragmentWeb';
import { getTemplateId } from '@/fragments/lib/templates';
import {
  ExecutionResult,
  ExecutionResultInterpreter,
  ExecutionResultWeb,
} from '@/fragments/lib/types';

const INTERPRETER_TEMPLATES = new Set(['code-interpreter-v1', 'axia-local']);

export function FragmentPreview({ result }: { result: ExecutionResult }) {
  const tplId = getTemplateId(result.template);
  if (INTERPRETER_TEMPLATES.has(tplId) || ('stdout' in result && !('srcDoc' in result) && !('url' in result))) {
    return <FragmentInterpreter result={result as ExecutionResultInterpreter} />;
  }
  return <FragmentWeb result={result as ExecutionResultWeb} />;
}
