/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // The app is fully client-rendered over static JSON in /public/data, so it deploys as-is to
  // Vercel. For a static host (Cloudflare Pages / S3), uncomment `output: 'export'` and run
  // `next build` — the `out/` directory is the deployable site.
  // output: 'export',
  images: { unoptimized: true },
};

export default nextConfig;
