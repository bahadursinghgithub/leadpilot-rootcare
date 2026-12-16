import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  cacheComponents: true,
  // The LeadPilot demo moved under /1/leadpilot-rootcare; keep the old links working.
  async redirects() {
    return [
      { source: "/try", destination: "/1/leadpilot-rootcare/try", permanent: true },
      { source: "/dashboard", destination: "/1/leadpilot-rootcare/dashboard", permanent: true },
    ];
  },
  partialPrefetching: true,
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
