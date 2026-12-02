const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/$/, "");

export type User = {
  id: number;
  email: string;
  display_name: string;
  is_active: boolean;
  role_codes: string[];
};

type TokenResponse = { access_token: string; token_type: string; expires_in: number };

async function request<T>(path: string, init: RequestInit = {}, token?: string): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status})`);
  }
  return body as T;
}

export const authApi = {
  login: (email: string, password: string) =>
    request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  bootstrap: (payload: { bootstrap_token: string; email: string; password: string; display_name: string }) =>
    request<TokenResponse>("/auth/bootstrap-admin", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: (token: string) => request<User>("/auth/me", {}, token),
  listUsers: (token: string) => request<User[]>("/auth/users", {}, token),
  updateUserRole: (token: string, userId: number, roleCode: string) =>
    request<User>(`/auth/users/${userId}/role`, {
      method: "PUT",
      body: JSON.stringify({ role_code: roleCode }),
    }, token),
  createUser: (
    token: string,
    payload: { email: string; password: string; display_name: string; role_code: string },
  ) =>
    request<User>("/auth/users", {
      method: "POST",
      body: JSON.stringify(payload),
    }, token),
};
