import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ApiConfigError,
  DEFAULT_API_URL,
  getApiBaseUrl,
  getApiHealth,
} from "./api";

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

describe("getApiBaseUrl — runtime et validation", () => {
  it("préfère API_INTERNAL_URL (URL vue par le serveur)", () => {
    vi.stubEnv("API_INTERNAL_URL", "http://api:8000");
    vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8000");
    expect(getApiBaseUrl()).toBe("http://api:8000");
  });

  it("refuse un schéma non HTTP", () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "file:///etc/passwd");
    expect(() => getApiBaseUrl()).toThrow(ApiConfigError);
  });

  it("refuse une URL absente en production (pas de repli silencieux)", () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("API_INTERNAL_URL", "");
    vi.stubEnv("NEXT_PUBLIC_API_URL", "");
    expect(() => getApiBaseUrl()).toThrow(ApiConfigError);
  });
});

describe("getApiHealth", () => {
  it("renvoie down sur délai dépassé", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new DOMException("timeout", "TimeoutError")),
    );
    expect(await getApiHealth()).toMatchObject({
      status: "down",
      reason: "délai dépassé",
    });
  });

  it("renvoie down sans appeler le réseau si la configuration est invalide", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "pas une url");
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    expect(await getApiHealth()).toMatchObject({
      status: "down",
      reason: "configuration de l'API invalide",
    });
    expect(fetchMock).not.toHaveBeenCalled();
  });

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
      reason: "réseau indisponible",
    });
  });
});
