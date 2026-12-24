import path from "node:path";
import type { NextConfig } from "next";

const rawProxyTarget = process.env.QUANT_API_PROXY_TARGET?.trim().replace(/\/$/, "");
const apiProxyTarget = rawProxyTarget
  ? rawProxyTarget.startsWith("http://") || rawProxyTarget.startsWith("https://")
    ? rawProxyTarget
    : `https://${rawProxyTarget}`
  : undefined;

const nextConfig: NextConfig = {
  ...(process.env.NEXT_OUTPUT_STANDALONE === "true"
    ? {
        output: "standalone",
        outputFileTracingRoot: path.join(__dirname, "../../"),
      }
    : {}),
  transpilePackages: ["@quant-ai/api-contracts"],
  poweredByHeader: false,
  async rewrites() {
    if (!apiProxyTarget) {
      return [];
    }
    return [
      {
        source: "/api/v1/:path*",
        destination: `${apiProxyTarget}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
