/**
 * Core HTTP helper for Mako Studio backend (`/api/*`).
 */

export async function makoFetch<T = any>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const resp = await fetch(path, {
    ...options,
    headers,
    cache: 'no-store',
  });
  const text = await resp.text();
  let data: any = null;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { ok: resp.ok, raw: text };
  }
  if (!resp.ok) {
    const errMsg =
      (data && (data.erro || data.error || data.message)) ||
      `HTTP ${resp.status} em ${path}`;
    throw new Error(String(errMsg));
  }
  return data as T;
}

export function makoGet<T = any>(path: string): Promise<T> {
  return makoFetch<T>(path, { method: 'GET' });
}

export function makoPost<T = any>(path: string, body: Record<string, unknown> = {}): Promise<T> {
  return makoFetch<T>(path, {
    method: 'POST',
    body: JSON.stringify(body),
  });
}

export function makoPatch<T = any>(path: string, body: Record<string, unknown> = {}): Promise<T> {
  return makoFetch<T>(path, {
    method: 'PATCH',
    body: JSON.stringify(body),
  });
}
