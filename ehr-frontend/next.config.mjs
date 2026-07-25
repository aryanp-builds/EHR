/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Allow the FastAPI base URL to be read on the client.
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL,
  },
  images: {
    // add your IPFS gateway / avatar hosts here if needed
    remotePatterns: [{ protocol: "https", hostname: "**" }],
  },
  // Run webpack in the main process (not a worker thread). On low-memory/no-swap
  // machines the separate build worker can crash with SIGBUS; this avoids it.
  experimental: {
    webpackBuildWorker: false,
  },
};

export default nextConfig;
