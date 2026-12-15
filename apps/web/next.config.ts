import type { NextConfig } from "next";

const config: NextConfig = {
  ...(process.env.GRIDFLEX_STATIC_EXPORT === "1"
    ? { output: "export", trailingSlash: true }
    : { output: "standalone" }),
  poweredByHeader: false,
  // The floating development badge otherwise covers the first touch target.
  devIndicators: false,
  agentRules: false,
  experimental: { agentUpgrade: false },
};
export default config;
