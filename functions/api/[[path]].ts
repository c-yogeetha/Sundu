interface Env {
  SUNDU_API_ORIGIN: string;
}

interface PagesContext {
  request: Request;
  env: Env;
}

export const onRequest = async ({ request, env }: PagesContext): Promise<Response> => {
  const configuredOrigin = env.SUNDU_API_ORIGIN?.trim();
  if (!configuredOrigin) {
    return Response.json(
      { error: "The Sundu API origin has not been configured in Cloudflare Pages." },
      { status: 503 }
    );
  }

  let upstreamOrigin: URL;
  try {
    upstreamOrigin = new URL(configuredOrigin);
  } catch {
    return Response.json({ error: "The configured Sundu API origin is invalid." }, { status: 500 });
  }

  if (upstreamOrigin.protocol !== "https:" && upstreamOrigin.hostname !== "localhost") {
    return Response.json({ error: "The Sundu API origin must use HTTPS." }, { status: 500 });
  }

  const incomingUrl = new URL(request.url);
  const upstreamUrl = new URL(incomingUrl.pathname + incomingUrl.search, upstreamOrigin);
  const upstreamRequest = new Request(upstreamUrl.toString(), request);
  return fetch(upstreamRequest);
};
