import { proxyPost } from "@/lib/backend-proxy";

export const maxDuration = 150;

export async function POST(request: Request) {
  return proxyPost(request, "/api/v1/compare");
}
