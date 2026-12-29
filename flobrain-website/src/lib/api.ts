/**
 * Flobrain API client (Axios-based).
 * Base URL: NEXT_PUBLIC_API_URL (e.g. http://127.0.0.1:8000)
 * Use api.* for auth; use apiClient + useQuery/useMutation for other collections.
 */

import { apiErrorDetail, fieldErrorsFromData } from "./api/common";
import { apiClient, getApiBaseUrl } from "./axios";

export type ApiResult<T> = {
  data?: T;
  /** One readable message: the backend's "detail", or its first field error. */
  error?: string;
  /** Field → first message, for 400/422 validation errors. */
  fieldErrors?: Record<string, string>;
  status: number;
};

const CONNECT_FALLBACK = "Couldn't connect to FloBrain";

/** Maps a failed request to ApiResult (backend errors: {"detail"} or {field: [msg]}). */
function normalizeError(err: unknown): ApiResult<never> {
  const response =
    err && typeof err === "object" && "response" in err
      ? (err as { response?: { data?: unknown; status?: number } }).response
      : undefined;
  if (!response) {
    // Network failure, timeout or unreachable backend.
    return { error: CONNECT_FALLBACK, status: 0 };
  }
  const status = response.status ?? 0;
  const fieldErrors = fieldErrorsFromData(response.data);
  return {
    error: apiErrorDetail(response.data) ?? CONNECT_FALLBACK,
    ...(Object.keys(fieldErrors).length ? { fieldErrors } : {}),
    status,
  };
}

export const api = {
  get baseUrl() {
    return getApiBaseUrl();
  },

  /**
   * Low-level request. Prefer auth methods or React Query for specific endpoints.
   */
  async request<T>(
    path: string,
    options: { method?: string; json?: object } = {}
  ): Promise<ApiResult<T>> {
    const { method = "GET", json } = options;
    try {
      const res = await apiClient.request<T>({
        url: path,
        method,
        data: json,
      });
      return {
        data: res.data,
        status: res.status,
      };
    } catch (err) {
      return normalizeError(err) as ApiResult<T>;
    }
  },

  // --- Auth (used by AuthContext; other data can use useQuery/useMutation + apiClient) ---

  async signIn(email: string, password: string) {
    return this.request<{
      access_token: string;
      refresh_token: string;
      userId: string;
    }>("/api/auth/signin/", {
      method: "POST",
      json: { email, password },
    });
  },

  async register(body: {
    name: string;
    email: string;
    password: string;
    phone?: string;
  }) {
    return this.request<{
      access_token: string;
      refresh_token: string;
      userId: string;
    }>("/api/auth/register/", {
      method: "POST",
      json: body,
    });
  },

  async signOut(userId: string, refreshToken: string | null) {
    return this.request<{ message: string }>("/api/auth/signout/", {
      method: "POST",
      json: { userId, refresh_token: refreshToken },
    });
  },

  /** POST /api/auth/verify-email/ with the token from the confirmation email. */
  async verifyEmail(token: string) {
    return this.request<{ message: string; email_verified: boolean }>("/api/auth/verify-email/", {
      method: "POST",
      json: { token },
    });
  },

  /** POST /api/auth/verify-email/ with the 6-digit code from the email (signed-in user). */
  async verifyEmailCode(code: string) {
    return this.request<{ message: string; email_verified: boolean }>("/api/auth/verify-email/", {
      method: "POST",
      json: { code },
    });
  },

  /** POST /api/auth/verify-email/resend/ — emails a new code (signed-in user). 429 = wait first. */
  async resendVerificationEmail() {
    return this.request<{ message: string }>("/api/auth/verify-email/resend/", { method: "POST" });
  },

  /** POST /api/auth/password-reset/ — answers the same whether or not the email has an account. */
  async requestPasswordReset(email: string) {
    return this.request<{ message: string }>("/api/auth/password-reset/", {
      method: "POST",
      json: { email },
    });
  },

  /** POST /api/auth/password-reset/verify/ — exchanges the emailed code for a short-lived reset token. */
  async verifyPasswordResetCode(email: string, code: string) {
    return this.request<{ reset_token: string }>("/api/auth/password-reset/verify/", {
      method: "POST",
      json: { email, code },
    });
  },

  /** POST /api/auth/password-reset/confirm/ — sets the new password; every old session ends. */
  async confirmPasswordReset(resetToken: string, newPassword: string) {
    return this.request<{ message: string }>("/api/auth/password-reset/confirm/", {
      method: "POST",
      json: { reset_token: resetToken, new_password: newPassword },
    });
  },

  async refreshToken(refresh: string) {
    return this.request<{ access: string }>("/api/auth/refresh/", {
      method: "POST",
      json: { refresh },
    });
  },

  // --- Profile (requires auth) ---

  async getProfile() {
    return this.request<{
      id: string;
      fullName: string;
      email: string;
      email_verified?: boolean;
      can_create_teams?: boolean;
    }>("/api/profile/");
  },

  async updateProfile(body: { fullName?: string; email?: string }) {
    return this.request<{ id: string; fullName: string; email: string; email_verified?: boolean }>("/api/profile/", {
      method: "PATCH",
      json: body,
    });
  },

  async changePassword(currentPassword: string, newPassword: string) {
    const res = await this.request<{
      message: string;
      access_token?: string;
      refresh_token?: string;
    }>("/api/profile/change-password/", {
      method: "POST",
      json: { current_password: currentPassword, new_password: newPassword },
    });
    // A password change ends every earlier session; keep this one with the new tokens.
    if (typeof window !== "undefined" && res.data?.access_token && res.data.refresh_token) {
      localStorage.setItem("flobrain_access_token", res.data.access_token);
      localStorage.setItem("flobrain_refresh_token", res.data.refresh_token);
    }
    return res;
  },

  async deleteAccount(password: string) {
    return this.request<{ message: string }>("/api/profile/delete/", {
      method: "POST",
      json: { password },
    });
  },

  // --- Memory graph (requires auth) ---

  async getMemoryGraph(params?: {
    search?: string;
    date_range?: string;
    memory_type?: string;
    min_relevance?: number;
  }) {
    const searchParams = new URLSearchParams();
    if (params?.search) searchParams.set("search", params.search);
    if (params?.date_range) searchParams.set("date_range", params.date_range);
    if (params?.memory_type) searchParams.set("memory_type", params.memory_type);
    if (params?.min_relevance != null)
      searchParams.set("min_relevance", String(params.min_relevance));
    const qs = searchParams.toString();
    const path = `/api/memory/graph/${qs ? `?${qs}` : ""}`;
    return this.request<{ nodes: MemoryNodeApi[]; links: { source: string; target: string }[] }>(
      path
    );
  },

  async getMemoryNode(id: string) {
    return this.request<MemoryNodeDetailApi>(`/api/memory/nodes/${id}/`);
  },

  async updateMemoryNode(id: string, body: MemoryNodeUpdate) {
    return this.request<MemoryNodeApi>(`/api/memory/nodes/${id}/`, {
      method: "PATCH",
      json: body,
    });
  },

  async deleteMemoryNode(id: string) {
    return this.request<void>(`/api/memory/nodes/${id}/`, { method: "DELETE" });
  },

  // --- Dashboard (health unauthenticated; memory-activity requires auth) ---

  async getDashboardHealth() {
    return this.request<DashboardHealthApi>("/api/dashboard/health/");
  },

  async getDashboardMemoryActivity() {
    return this.request<DashboardMemoryActivityApi>("/api/dashboard/memory-activity/");
  },

  async getDashboardErrorLogs() {
    return this.request<DashboardErrorLogsApi>("/api/dashboard/error-logs/");
  },

  // --- Brain / Chat (requires auth) ---

  async getChats() {
    return this.request<BrainChatApi[]>("/api/brain/chats/");
  },

  async createChat(title?: string) {
    return this.request<BrainChatDetailApi>("/api/brain/chats/", {
      method: "POST",
      json: { title: title ?? "New Chat" },
    });
  },

  async getChat(chatId: number) {
    return this.request<BrainChatDetailApi>(`/api/brain/chats/${chatId}/`);
  },

  async updateChat(chatId: number, title: string) {
    return this.request<BrainChatDetailApi>(`/api/brain/chats/${chatId}/`, {
      method: "PATCH",
      json: { title },
    });
  },

  async deleteChat(chatId: number) {
    return this.request<void>(`/api/brain/chats/${chatId}/`, {
      method: "DELETE",
    });
  },

  async sendMessage(chatId: number, text: string, image?: string) {
    return this.request<BrainChatDetailApi>(`/api/brain/chats/${chatId}/send/`, {
      method: "POST",
      json: { text, image: image ?? "" },
    });
  },
};

export type DashboardHealthApi = {
  status: "ok" | "degraded";
  backend: string;
  database: string;
  allSystemsOperational: boolean;
  system_status: "online" | "idle" | "loading" | "offline" | "critical_error";
};

export type DashboardMemoryActivityApi = {
  today_count: number;
  week_count: number;
  total_count: number;
  week_percentage: string;
  week_positive: boolean;
  heatmap: number[][];
};

export type MemoryNodeApi = {
  id: string;
  name: string;
  val: number;
  group: string;
  memory_type?: string;
  relevance?: number;
  created_at?: string | null;
  /** Canonical memory text (detail and PATCH responses). */
  content?: string;
  /** Excluded memories are kept but never recalled into chat. */
  is_excluded?: boolean;
  index_status?: "pending" | "indexed" | "failed";
};

export type MemoryNodeUpdate = {
  content?: string;
  is_excluded?: boolean;
};

export type MemoryNodeConnectionEntry = {
  id: string;
  name: string;
  group: string;
};

export type MemoryNodeDetailApi = MemoryNodeApi & {
  connections: {
    outgoing: MemoryNodeConnectionEntry[];
    incoming: MemoryNodeConnectionEntry[];
    total: number;
  };
};

export type BrainMessageApi = {
  id: string;
  role: string;
  type: "user" | "assistant";
  text?: string | null;
  image?: string | null;
  timestamp?: string | null;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
};

export type ChatUsageApi = {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  model: string;
  provider?: string;
  estimated?: boolean;
};

export type BrainChatApi = {
  id: number;
  title: string;
  timestamp: string;
  messages: BrainMessageApi[];
};

export type BrainChatDetailApi = BrainChatApi & {
  usage?: ChatUsageApi | null;
};

export type DashboardErrorLogEntry = {
  level: "warning" | "error";
  message: string;
  timestamp: string;
};

export type DashboardErrorLogsApi = {
  "error-logs": DashboardErrorLogEntry[];
};

// --- Contact (public) and memory save: throw on error, for useMutation ---

export const CONTACT_COMPANY_TYPES = [
  { value: "startup", label: "Startup" },
  { value: "smb", label: "Small / medium business" },
  { value: "enterprise", label: "Enterprise" },
  { value: "agency", label: "Agency" },
  { value: "nonprofit", label: "Nonprofit" },
  { value: "other", label: "Other" },
] as const;

export type ContactCompanyType = (typeof CONTACT_COMPANY_TYPES)[number]["value"];

export type ContactPayload = {
  name: string;
  email: string;
  companyType: ContactCompanyType | "";
  message: string;
};

/** Backend limits (contact/views.py). */
export const CONTACT_LIMITS = { field: 500, message: 5000 } as const;

const CONTACT_EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Field → message, mirroring the backend's checks. Empty when valid. */
export function validateContact(payload: ContactPayload): Partial<Record<keyof ContactPayload, string>> {
  const errors: Partial<Record<keyof ContactPayload, string>> = {};
  const name = payload.name.trim();
  const email = payload.email.trim();
  const message = payload.message.trim();
  if (!name) errors.name = "This field is required.";
  else if (name.length > CONTACT_LIMITS.field) errors.name = `At most ${CONTACT_LIMITS.field} characters.`;
  if (!email) errors.email = "This field is required.";
  else if (email.length > CONTACT_LIMITS.field || !CONTACT_EMAIL_RE.test(email)) errors.email = "Enter a valid email address.";
  if (!CONTACT_COMPANY_TYPES.some((type) => type.value === payload.companyType)) errors.companyType = "Pick a company type.";
  if (!message) errors.message = "This field is required.";
  else if (message.length > CONTACT_LIMITS.message) errors.message = `At most ${CONTACT_LIMITS.message} characters.`;
  return errors;
}

/** POST /api/contact/ — 200 {success}, 422 {field: [msg]}, 429 throttled, 503 {detail}. */
export async function submitContact(payload: ContactPayload): Promise<{ success: true }> {
  const { data } = await apiClient.post<{ success: true }>("/api/contact/", {
    name: payload.name.trim(),
    email: payload.email.trim(),
    companyType: payload.companyType,
    message: payload.message.trim(),
  });
  return data;
}

export const MEMORY_TYPES = ["chunk", "summary", "interaction", "workflow"] as const;
export type MemoryType = (typeof MEMORY_TYPES)[number];

/** Backend limits (memory/serializers.py MemorySaveSerializer). */
export const MEMORY_LIMITS = { content: 10000, name: 255 } as const;

export type MemorySavePayload = {
  content: string;
  name?: string;
  memory_type?: MemoryType;
  /** 0..1, default 0.5 */
  importance?: number;
};

export type MemorySaveResult = {
  status: "saved";
  index_status: "pending" | "indexed" | "failed";
  deduplicated: boolean;
  binary_index: number;
  tier: number;
  node_id: string;
};

/** POST /api/memory/save/ */
export async function saveMemory(payload: MemorySavePayload): Promise<MemorySaveResult> {
  const content = payload.content.trim();
  if (!content) throw new Error("Write something to remember.");
  if (content.length > MEMORY_LIMITS.content) throw new Error(`At most ${MEMORY_LIMITS.content} characters.`);
  const body: MemorySavePayload = { content };
  const name = payload.name?.trim();
  if (name) body.name = name.slice(0, MEMORY_LIMITS.name);
  if (payload.memory_type) body.memory_type = payload.memory_type;
  if (payload.importance !== undefined) body.importance = Math.min(1, Math.max(0, payload.importance));
  const { data } = await apiClient.post<MemorySaveResult>("/api/memory/save/", body);
  return data;
}

// Re-export for team: use apiClient for custom requests + React Query
export { apiClient } from "./axios";
