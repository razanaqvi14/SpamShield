import type { NextConfig } from "next";

/*
 * NEXT_PUBLIC_API_BASE_URL is compiled into the static bundle. On Render (which sets
 * RENDER=true during builds) a missing or non-HTTPS value would ship a site that silently
 * calls localhost, so fail the build instead. Local builds keep the localhost fallback.
 */
if (process.env.RENDER) {
  const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (!apiBase || !apiBase.startsWith("https://")) {
    throw new Error(
      "NEXT_PUBLIC_API_BASE_URL must be set to the API's https:// URL in the Render static site's environment.",
    );
  }
}

const nextConfig: NextConfig = {
  // Static export for Render Static Site deployment (no Node.js runtime server required)
  output: "export",
  trailingSlash: true,
  images: {
    unoptimized: true,
  },
  reactStrictMode: true,
};

export default nextConfig;
