import { afterEach, describe, expect, it, vi } from "vitest";

import { DEFAULT_API_URL, getApiBaseUrl, getApiHealth } from "./api";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("getApiBaseUrl", () => {
  it("utilise le défaut de développement si NEXT_PUBLIC_API_URL est absente", () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "");
    expect(getApiBaseUrl()).toBe(DEFAULT_API_URL);
  });

  it("lit NEXT_PUBLIC_API_URL et retire la barre finale", () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "http://api:8000/");
    expect(getApiBaseUrl()).toBe("http://api:8000");
  });
});

describe("getApiHealth", () => {
  it("interroge uniquement /healthz de l'API configurée", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "http://api:8000");
    const fetchMock = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);

    const health = await getApiHealth();

    expect(health.status).toBe("up");
    expect(fetchMock).toHaveBeenCalledOnce();
    expect(fetchMock.mock.calls[0]?.[0]).toBe("http://api:8000/healthz");
  });

  it("renvoie down sur une réponse en erreur", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(null, { status: 503 })),
    );
    expect(await getApiHealth()).toMatchObject({
      status: "down",
      reason: "HTTP 503",
    });
  });

  it("renvoie down sans lever si le réseau échoue", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("fetch failed")),
    );
    expect(await getApiHealth()).toMatchObject({
      status: "down",
      reason: "TypeError",
    });
  });
});
