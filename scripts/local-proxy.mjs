import http from "node:http";

const PROXY_PORT = Number(process.env.GRAMTUBE_PROXY_PORT || 8080);
const BACKEND_HOST = "127.0.0.1";
const BACKEND_PORT = 8000;
const FRONTEND_HOST = "127.0.0.1";
const FRONTEND_PORT = 3000;

const server = http.createServer((req, res) => {
  const url = req.url || "/";
  const isApi = url.startsWith("/api/") || url === "/api";
  const targetHost = isApi ? BACKEND_HOST : FRONTEND_HOST;
  const targetPort = isApi ? BACKEND_PORT : FRONTEND_PORT;

  const headers = { ...req.headers };
  const clientIp = req.socket.remoteAddress || "127.0.0.1";
  headers["x-forwarded-for"] = headers["x-forwarded-for"]
    ? `${headers["x-forwarded-for"]}, ${clientIp}`
    : clientIp;
  headers["x-forwarded-host"] = req.headers.host || `127.0.0.1:${PROXY_PORT}`;

  const proxyReq = http.request(
    {
      hostname: targetHost,
      port: targetPort,
      path: url,
      method: req.method,
      headers,
    },
    (proxyRes) => {
      res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
      // Flush immediately so SSE (/api/progress/{id}?stream=1) never buffers
      if (typeof res.flushHeaders === "function") {
        res.flushHeaders();
      }
      proxyRes.pipe(res);
    }
  );

  proxyReq.on("error", () => {
    if (!res.headersSent) {
      res.writeHead(502, { "Content-Type": "application/json" });
    }
    res.end(JSON.stringify({ detail: "Upstream service unavailable" }));
  });

  req.pipe(proxyReq);
});

server.listen(PROXY_PORT, "127.0.0.1", () => {
  console.log(`Gramtube unified proxy listening on http://127.0.0.1:${PROXY_PORT}`);
});
