const TOKEN_KEY = 'omni_jwt_token';
const USER_KEY = 'omni_auth_user';

export function getAuthToken(): string {
  try {
    return localStorage.getItem(TOKEN_KEY) || '';
  } catch {
    return '';
  }
}

export function setAuthSession(token: string, user?: unknown): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
    if (user !== undefined) {
      if (user) {
        localStorage.setItem(USER_KEY, JSON.stringify(user));
      } else {
        localStorage.removeItem(USER_KEY);
      }
    }
  } catch {
    // Ignore storage quota / private mode failures
  }
}

export function clearAuthSession(): void {
  setAuthSession('', null);
}

function buildHeaders(hasBody: boolean, extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  if (hasBody && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const token = getAuthToken();
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  return headers;
}

async function parseErrorMessage(res: Response): Promise<string> {
  const fallback = `HTTP ${res.status} ${res.statusText || ''}`.trim();
  try {
    const ct = res.headers.get('content-type') || '';
    if (ct.includes('application/json')) {
      const data = await res.json();
      if (typeof data?.detail === 'string' && data.detail) return data.detail;
      if (typeof data?.message === 'string' && data.message) return data.message;
      if (typeof data?.error === 'string' && data.error) return data.error;
    } else {
      const txt = await res.text();
      if (txt && txt.length < 300) return txt;
    }
  } catch {
    // fallback below
  }
  return fallback;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
  const hasJsonBody = body !== undefined && !isFormData;

  const init: RequestInit = {
    method,
    credentials: 'include',
    headers: buildHeaders(hasJsonBody),
  };

  if (body !== undefined) {
    init.body = isFormData ? (body as FormData) : JSON.stringify(body);
  }

  let res: Response;
  const upperMethod = method.toUpperCase();
  try {
    res = await fetch(path, init);
  } catch (err) {
    if (upperMethod === 'GET') {
      await new Promise((resolve) => setTimeout(resolve, 150));
      try {
        res = await fetch(path, init);
      } catch (retryErr) {
        const msg = retryErr instanceof Error ? retryErr.message : 'Network request failed';
        throw new Error(`Không thể kết nối máy chủ (${msg}).`);
      }
    } else {
      const msg = err instanceof Error ? err.message : 'Network request failed';
      throw new Error(`Không thể kết nối máy chủ (${msg}).`);
    }
  }

  if (!res.ok) {
    const msg = await parseErrorMessage(res);
    throw new Error(msg);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}

export function apiGet<T>(path: string): Promise<T> {
  return request<T>('GET', path);
}

export function apiPost<T>(path: string, body?: unknown): Promise<T> {
  return request<T>('POST', path, body ?? {});
}

export function apiPut<T>(path: string, body?: unknown): Promise<T> {
  return request<T>('PUT', path, body ?? {});
}

export function apiDelete<T>(path: string): Promise<T> {
  return request<T>('DELETE', path);
}
