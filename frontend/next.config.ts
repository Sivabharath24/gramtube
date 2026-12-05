import type { NextConfig } from "next";

const isGithubPages = process.env.GITHUB_PAGES === "1";

const nextConfig: NextConfig = {
  output: isGithubPages
    ? "export"
    : process.env.NEXT_OUTPUT_STANDALONE === "1"
    ? "standalone"
    : undefined,
  basePath: isGithubPages ? "/gramtube" : undefined,
  assetPrefix: isGithubPages ? "/gramtube/" : undefined,
  trailingSlash: isGithubPages ? true : undefined,
  images: {
    unoptimized: true,
  },
};

export default nextConfig;
