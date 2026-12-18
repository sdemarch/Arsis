// Vercel Routing Middleware: proxies /api and /health to the Railway backend of the
// current environment. vercel.json rewrites cannot read environment variables, so the
// target lives here: BACKEND_URL is set per environment in the Vercel project
// (Production -> production Railway service, Preview -> arsis-staging).
//
// No imports on purpose: middleware runs on the Edge runtime, and the root of
// @vercel/functions pulls in Node-only modules (fs, os, path) that crash it. The
// x-middleware-rewrite header is exactly what its rewrite() helper returns.

export const config = {
  matcher: ['/api/:path*', '/health/:path*'],
};

export default function middleware(request) {
  const backend = (process.env.BACKEND_URL ?? '').trim();
  if (!backend) {
    // Fail loudly rather than silently sending a preview to the production backend.
    return new Response('BACKEND_URL is not configured for this deployment', { status: 502 });
  }
  let destination;
  try {
    const url = new URL(request.url);
    destination = new URL(url.pathname + url.search, backend);
  } catch {
    return new Response('BACKEND_URL is not a valid absolute URL (https://...)', { status: 502 });
  }
  return new Response(null, { headers: { 'x-middleware-rewrite': destination.href } });
}
