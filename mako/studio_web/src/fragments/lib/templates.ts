/**
 * Adapted from E2B Fragments (`e2b-dev/fragments/lib/templates.ts`, Apache-2.0 License).
 * Preserves all original templates and adds `axia-local` and `html-sandbox` for zero-key
 * local execution alongside E2B cloud sandboxes.
 */

export function getTemplateIdSuffix(id: string) {
  return id;
}

export function getTemplateId(id: string) {
  return (id || 'code-interpreter-v1').replace(/-dev$/, '');
}

const templates = {
  'code-interpreter-v1': {
    name: 'Python (Sandbox Local / E2B)',
    lib: ['python', 'numpy', 'pandas', 'matplotlib'],
    file: 'script.py',
    instructions:
      'Executa código Python com stdout/stderr e gráficos. Usa E2B quando E2B_API_KEY está ativa ou o sandbox local do Mako.',
    port: null as number | null,
  },
  'axia-local': {
    name: 'Axia (.ax 0-MUL Nativo)',
    lib: ['axia_lang', 'std.win32'],
    file: 'main.ax',
    instructions: 'Executa código na linguagem Axia (.ax) diretamente no runtime oficial da Axia.',
    port: null as number | null,
  },
  'html-sandbox': {
    name: 'Web HTML / CSS / JS',
    lib: ['html5', 'css3', 'javascript'],
    file: 'index.html',
    instructions: 'Página interativa HTML/CSS/JS com prévia ao vivo em iframe sandboxed.',
    port: 3000 as number | null,
  },
  'nextjs-developer': {
    name: 'React / Next.js',
    lib: ['react@18', 'typescript', 'tailwindcss'],
    file: 'pages/index.tsx',
    instructions: 'Componente React / página Next.js com recarregamento instantâneo.',
    port: 3000 as number | null,
  },
  'vue-developer': {
    name: 'Vue.js',
    lib: ['vue@3', 'tailwindcss'],
    file: 'app/app.vue',
    instructions: 'Aplicação Vue 3 com prévia interativa.',
    port: 3000 as number | null,
  },
  'streamlit-developer': {
    name: 'Streamlit',
    lib: ['streamlit', 'pandas', 'numpy', 'matplotlib'],
    file: 'app.py',
    instructions: 'App Streamlit de análise de dados.',
    port: 8501 as number | null,
  },
  'gradio-developer': {
    name: 'Gradio',
    lib: ['gradio', 'pandas', 'numpy'],
    file: 'app.py',
    instructions: 'Interface Gradio Blocks/Interface.',
    port: 7860 as number | null,
  },
};

export type TemplateId = keyof typeof templates;
export type Templates = typeof templates;
export default templates;

export function templatesToPrompt(t: Templates) {
  return Object.entries(t)
    .map(
      ([id, tpl], index) =>
        `${index + 1}. ${id}: "${tpl.instructions}". File: ${tpl.file || 'none'}. Dependencies: ${tpl.lib.join(', ')}. Port: ${tpl.port || 'none'}.`,
    )
    .join('\n');
}
