import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Pas d'en-tête « X-Powered-By » : inutile et révèle la stack.
  poweredByHeader: false,
  reactStrictMode: true,
};

export default nextConfig;
