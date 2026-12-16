import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // vercel dev --local proxies 127.0.0.1 to a Next.js dev server on localhost.
  allowedDevOrigins: process.env.VERCEL_ENV === "development" ? ["127.0.0.1"] : undefined,
  // Self-contained server only for the Docker image (web/Dockerfile sets this);
  // local `pnpm start` keeps the default output.
  output: process.env.NEXT_OUTPUT_STANDALONE === "1" ? "standalone" : undefined,
  // Production rehearsals must not reuse a stale stylesheet after a rebuild.
  experimental: { turbopackFileSystemCacheForBuild: false },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
