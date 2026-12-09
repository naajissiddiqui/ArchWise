import type { NextConfig } from "next";

const LOCAL_BACKEND_URL = (
  process.env.BACKEND_URL ?? (process.env.VERCEL ? "" : "http://127.0.0.1:8000")
).replace(/\/$/, "");

const nextConfig: NextConfig = {
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    if (!LOCAL_BACKEND_URL) {
      return [];
    }
    return [
      {
        source: "/api/:path*",
        destination: `${LOCAL_BACKEND_URL}/api/:path*`,
      },
      {
        source: "/health",
        destination: `${LOCAL_BACKEND_URL}/health`,
      },
    ];
  },
};

export default nextConfig;
