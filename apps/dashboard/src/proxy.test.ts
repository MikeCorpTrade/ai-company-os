// @vitest-environment node
import { NextRequest } from "next/server";
import { afterEach, describe, expect, it, vi } from "vitest";

import * as proxyModule from "./proxy";

function statusFor(host?: string): number | "accepté" {
  const request = new NextRequest("http://127.0.0.1:3000/", {
    headers: host === undefined ? {} : { host },
  });
  return proxyModule.proxy(request)?.status ?? "accepté";
}

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("proxy (TS-014)", () => {
  it.each(["localhost", "localhost:3000", "127.0.0.1:13000", "LocalHost:3000"])(
    "accepte %s",
    (host) => {
      expect(statusFor(host)).toBe("accepté");
    },
  );

  it.each([
    "evil.example",
    "evil.example:3000",
    "localhost.evil.example",
    "localhost.",
    "localhost:3000@evil.example",
    "localhost, evil.example",
    "192.168.1.10:3000",
    "0.0.0.0:3000",
    "[::1]:3000",
    "",
    undefined,
  ])("refuse %s", (host) => {
    expect(statusFor(host)).toBe(403);
  });

  it("suit DASHBOARD_ALLOWED_HOSTS, sans joker", () => {
    vi.stubEnv("DASHBOARD_ALLOWED_HOSTS", " Bureau , [::1]");
    expect(statusFor("bureau:3000")).toBe("accepté");
    expect(statusFor("[::1]:3000")).toBe("accepté");
    expect(statusFor("localhost:3000")).toBe(403);

    vi.stubEnv("DASHBOARD_ALLOWED_HOSTS", "*");
    expect(statusFor("evil.example")).toBe(403);
  });

  it("ne garde que les hôtes locaux si la variable est vide", () => {
    vi.stubEnv("DASHBOARD_ALLOWED_HOSTS", " ");
    expect(statusFor("localhost:3000")).toBe("accepté");
    expect(statusFor("evil.example")).toBe(403);
  });

  it("n'exclut aucune route", () => {
    expect(proxyModule).not.toHaveProperty("config");
  });
});
