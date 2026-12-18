// Vercel Routing Middleware: proxies /api and /health to the Railway backend of the
// current environment. vercel.json rewrites cannot read environment variables, so the
// target lives here: BACKEND_URL is set per environment in the Vercel project
// (Production -> arsis-production, Preview -> arsis-staging).
import { rewrite } from '@vercel/functions';

export const config = {
  matcher: ['/api/:path*', '/health/:path*'],
};

export default function middleware(request) {
  const backend = process.env.BACKEND_URL;
  if (!backend) {
    // Fail loudly rather than silently sending a preview to the production backend.
    return new Response('BACKEND_URL is not configured for this deployment', { status: 502 });
  }
  const url = new URL(request.url);
  return rewrite(new URL(url.pathname + url.search, backend));
}
