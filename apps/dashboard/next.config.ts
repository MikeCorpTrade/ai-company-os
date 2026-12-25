import { fileURLToPath } from "node:url";
import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV !== "production";

// Origine de l'API vue par le navigateur (figée au build) : seule destination réseau autorisée.
function publicApiOrigin(): string {
  const raw =
    process.env.NEXT_PUBLIC_API_URL?.trim() || "http://localhost:8000";
  try {
    return new URL(raw).origin;
  } catch {
    return "";
  }
}

// CSP restrictive. Next.js injecte des scripts inline : 'unsafe-inline' reste nécessaire
// tant qu'une CSP à nonce (middleware) n'est pas en place ; 'unsafe-eval' en dev seulement.
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "font-src 'self'",
  `connect-src 'self' ${publicApiOrigin()}`.trim(),
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "no-referrer" },
  {
    key: "Permissions-Policy",
    value: "camera=(), microphone=(), geolocation=(), payment=()",
  },
];

const nextConfig: NextConfig = {
  // Pas d'en-tête « X-Powered-By » : inutile et révèle la stack.
  poweredByHeader: false,
  // Image Docker (TS-004) : serveur autonome minimal dans .next/standalone. Racine de traçage
  // = racine du workspace pnpm, pour y inclure les dépendances hissées dans node_modules/.
  output: "standalone",
  outputFileTracingRoot: fileURLToPath(new URL("../..", import.meta.url)),
  reactStrictMode: true,
  // Aucune image servie : l'optimiseur (sharp/libvips) n'est jamais sollicité.
  images: { unoptimized: true },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
