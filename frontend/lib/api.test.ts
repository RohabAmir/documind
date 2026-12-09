import { describe, expect, it, vi } from "vitest";
import { ApiError, createApiClient, formatBytes } from "./api";

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("api client", () => {
  it("lists organizations", async () => {
    const page = { items: [{ id: 1, slug: "acme" }], total: 1, limit: 50, offset: 0 };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    const api = createApiClient("http://api", fetchMock);
    const result = await api.listOrganizations();
    expect(fetchMock).toHaveBeenCalledWith("http://api/orgs", undefined);
    expect(result.items[0].slug).toBe("acme");
  });

  it("lists organizations with pagination params", async () => {
    const page = { items: [], total: 0, limit: 5, offset: 10 };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    const api = createApiClient("http://api", fetchMock);
    await api.listOrganizations({ limit: 5, offset: 10 });
    expect(fetchMock.mock.calls[0][0]).toBe("http://api/orgs?limit=5&offset=10");
  });

  it("raises ApiError with the server error message", async () => {
    const body = { error: { code: "conflict", message: "slug already taken", request_id: "r1" } };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(body, 409));
    const api = createApiClient("http://api", fetchMock);
    await expect(api.createOrganization("A", "acme")).rejects.toEqual(
      new ApiError(409, "slug already taken"),
    );
  });

  it("lists documents with pagination params", async () => {
    const page = { items: [], total: 0, limit: 10, offset: 20 };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    const api = createApiClient("http://api", fetchMock);
    const result = await api.listDocuments("a b", { limit: 10, offset: 20 });
    expect(fetchMock.mock.calls[0][0]).toBe("http://api/orgs/a%20b/documents?limit=10&offset=20");
    expect(result.total).toBe(0);
  });

  it("lists documents with a search term", async () => {
    const page = { items: [], total: 0, limit: 50, offset: 0 };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    const api = createApiClient("http://api", fetchMock);
    await api.listDocuments("acme", { search: "q1 report&x" });
    expect(fetchMock.mock.calls[0][0]).toBe("http://api/orgs/acme/documents?search=q1+report%26x");
  });

  it("lists documents with a sort field and direction", async () => {
    const page = { items: [], total: 0, limit: 50, offset: 0 };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(page));
    const api = createApiClient("http://api", fetchMock);
    await api.listDocuments("acme", { sort: "size_bytes", order: "asc" });
    expect(fetchMock.mock.calls[0][0]).toBe(
      "http://api/orgs/acme/documents?sort=size_bytes&order=asc",
    );
  });

  it("encodes the org slug in document URLs", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    const api = createApiClient("http://api", fetchMock);
    await api.deleteDocument("a b", 3);
    expect(fetchMock.mock.calls[0][0]).toBe("http://api/orgs/a%20b/documents/3");
  });
});

describe("formatBytes", () => {
  it.each([
    [512, "512 B"],
    [2048, "2.0 KB"],
    [5 * 1024 * 1024, "5.0 MB"],
  ])("%i -> %s", (input, expected) => {
    expect(formatBytes(input)).toBe(expected);
  });
});
