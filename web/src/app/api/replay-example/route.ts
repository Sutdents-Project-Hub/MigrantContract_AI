import { errorResponse, proxyBackend } from "@/lib/backend-proxy";

export async function GET(request: Request) {
  const id = new URL(request.url).searchParams.get("id");
  if (id !== null && id.match(/^[a-z][a-z0-9_-]{0,39}$/)?.[0] !== id) {
    return errorResponse("invalid_input", "Enter a valid replay ID.", 400);
  }
  const query = id === null ? "" : `?id=${encodeURIComponent(id)}`;
  return proxyBackend(`/api/v1/replay-example${query}`);
}
