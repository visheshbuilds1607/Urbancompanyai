// On Vercel Services, vercel.json routes /api/* to FastAPI before Next.js sees it.
// Everywhere else (local dev, or a separately hosted backend) Next.js proxies /api/* itself.
const backend = process.env.BACKEND_URL || (process.env.VERCEL ? "" : "http://127.0.0.1:8000");

/** @type {import('next').NextConfig} */
const nextConfig = {
  agentRules: false,
  async rewrites() {
    return backend ? [{ source: "/api/:path*", destination: `${backend.replace(/\/$/, "")}/api/:path*` }] : [];
  },
};

export default nextConfig;
