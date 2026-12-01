import type { NextConfig } from "next";

const apiProxyTarget = process.env.QUANT_API_PROXY_TARGET?.replace(/\/$/, "");

const nextConfig: NextConfig = {
  ...(process.env.NEXT_OUTPUT_STANDALONE === "true"
    ? { output: "standalone" }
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
