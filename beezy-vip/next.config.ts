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
      // Obvious aliases and legal shortcuts. /sign-in and /sign-up are real
      // pages since OPS-204 (embedded Clerk components), not aliases of
      // /login and /signup, so they are no longer redirected here.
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
          // challenges.cloudflare.com is Cloudflare Turnstile, Clerk's bot protection: Clerk documents it as required in script-src, frame-src and connect-src or the sign-up captcha fails and the form spins forever.
          // cdn.protect.clerk.com serves Clerk Protect modules that ClerkJS waits on during load; without it in script-src and connect-src the handoff shell stalls and sign-in times out (OPS-148).
          {
            key: "Content-Security-Policy",
            value: "script-src 'self' 'unsafe-eval' 'unsafe-inline' https://clerk.com https://*.clerk.accounts.dev https://clerk.beezy.fyi https://challenges.cloudflare.com https://cdn.protect.clerk.com; frame-src 'self' https://challenges.cloudflare.com; connect-src 'self' https://clerk.beezy.fyi https://challenges.cloudflare.com https://cdn.protect.clerk.com;",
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
