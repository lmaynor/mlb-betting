import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Retired routes. /sports/[sport] became /picks/[sport] for every sport (see lib/ia.ts).
  async redirects() {
    return [
      // AEO-02 / RUL-20261123: /tools is retired; /ev is the live +EV scanner and is anonymously readable
      { source: '/tools', destination: '/ev', permanent: true },
      { source: '/sports/:sport', destination: '/picks/:sport', permanent: true },
      // the +EV Terminal was folded into the Odds Terminal; the screen now lives at /ev
      { source: '/ev/odds', has: [{ type: 'query', key: 'view', value: 'game_lines' }], destination: '/ev/games', permanent: true },
      { source: '/ev/odds', destination: '/ev', permanent: true },
      // Obvious aliases, Clerk standard paths and legal shortcuts
      { source: '/sign-in', destination: '/login', permanent: true },
      { source: '/sign-up', destination: '/signup', permanent: true },
      { source: '/terms', destination: '/legal/terms', permanent: true },
      { source: '/privacy', destination: '/legal/privacy', permanent: true },
      { source: '/refunds', destination: '/legal/refunds', permanent: true },
      { source: '/responsible-gambling', destination: '/legal/responsible-gambling', permanent: true },
      { source: '/contact', destination: '/about', permanent: false },
    ];
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          // clerk.beezy.fyi is the production Clerk instance's custom domain and must stay in script-src or the sign-in/sign-up forms render blank.
          {
            key: "Content-Security-Policy",
            value: "script-src 'self' 'unsafe-eval' 'unsafe-inline' https://clerk.com https://*.clerk.accounts.dev https://clerk.beezy.fyi;",
          },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        ],
      },
    ];
  },
};

export default nextConfig;
