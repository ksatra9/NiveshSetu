export type AuthCallback = {
  accessToken: string | null;
  refreshToken: string | null;
  type: string | null;
  error: string | null;
};

export function parseAuthCallback(location: Pick<Location, "hash" | "search">): AuthCallback {
  const fragment = new URLSearchParams(location.hash.replace(/^#/, ""));
  const query = new URLSearchParams(location.search);
  return {
    accessToken: fragment.get("access_token") || query.get("access_token"),
    refreshToken: fragment.get("refresh_token") || query.get("refresh_token"),
    type: fragment.get("type") || query.get("type"),
    error: fragment.get("error_code") || query.get("error_code") || fragment.get("error") || query.get("error"),
  };
}
