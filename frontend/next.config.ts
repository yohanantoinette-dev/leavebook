import type { NextConfig } from "next";

// The browser only ever talks to this server, which forwards /api to Django. One address
// means the session cookie is first-party and no CORS rules are needed.
// Next.js stores this value when it builds, so changing it needs a rebuild.
const backend = process.env.BACKEND_URL ?? "http://localhost:8000";

const config: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default config;
