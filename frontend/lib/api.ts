/**
 * Typed client for the DocuMind API. All network access from the UI goes
 * through here so pages stay simple and the client is unit-testable.
 */
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export interface Organization {
  id: number;
  name: string;
  slug: string;
  created_at: string;
}

export interface OrganizationPage {
  items: Organization[];
  total: number;
  limit: number;
  offset: number;
}

export interface DocumentSummary {
  id: number;
  organization_id: number;
  title: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  status: string;
  created_at: string;
}

export interface DocumentPage {
  items: DocumentSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface PageParams {
  limit?: number;
  offset?: number;
}

export interface DocumentListParams extends PageParams {
  /** Case-insensitive title filter. Blank values are ignored by the server. */
  search?: string;
  /** Column to sort by. Defaults to `created_at` on the server. */
  sort?: "created_at" | "title" | "size_bytes";
  /** Sort direction. Defaults to `desc` on the server. */
  order?: "asc" | "desc";
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type FetchLike = typeof fetch;

export function createApiClient(baseUrl: string = API_BASE_URL, fetchImpl: FetchLike = fetch) {
  async function request<T>(path: string, init?: RequestInit): Promise<T> {
    const res = await fetchImpl(`${baseUrl}${path}`, init);
    if (!res.ok) {
      let detail = res.statusText;
      try {
        const body = await res.json();
        const message = body?.error?.message;
        if (typeof message === "string") detail = message;
      } catch {
        /* non-JSON error body */
      }
      throw new ApiError(res.status, detail || `Request failed with ${res.status}`);
    }
    return (res.status === 204 ? undefined : await res.json()) as T;
  }

  function pageQuery(params: DocumentListParams): string {
    const query = new URLSearchParams();
    if (params.limit !== undefined) query.set("limit", String(params.limit));
    if (params.offset !== undefined) query.set("offset", String(params.offset));
    if (params.search !== undefined) query.set("search", params.search);
    if (params.sort !== undefined) query.set("sort", params.sort);
    if (params.order !== undefined) query.set("order", params.order);
    const qs = query.toString();
    return qs ? `?${qs}` : "";
  }

  return {
    health: () => request<{ status: string }>("/health"),
    listOrganizations: (page: PageParams = {}) =>
      request<OrganizationPage>(`/orgs${pageQuery(page)}`),
    createOrganization: (name: string, slug: string) =>
      request<Organization>("/orgs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, slug }),
      }),
    listDocuments: (orgSlug: string, params: DocumentListParams = {}) =>
      request<DocumentPage>(`/orgs/${encodeURIComponent(orgSlug)}/documents${pageQuery(params)}`),
    uploadDocument: (orgSlug: string, file: File) => {
      const form = new FormData();
      form.append("file", file);
      return request<DocumentSummary>(`/orgs/${encodeURIComponent(orgSlug)}/documents`, {
        method: "POST",
        body: form,
      });
    },
    deleteDocument: (orgSlug: string, id: number) =>
      request<void>(`/orgs/${encodeURIComponent(orgSlug)}/documents/${id}`, { method: "DELETE" }),
  };
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit++;
  }
  return `${value.toFixed(1)} ${units[unit]}`;
}
