import test from "node:test";
import assert from "node:assert/strict";
import { parseAuthCallback } from "../src/auth-callback.ts";

test("reads Supabase recovery sessions from a URL fragment", () => {
  assert.deepEqual(
    parseAuthCallback({
      hash: "#access_token=access123&refresh_token=refresh123&type=recovery",
      search: "",
    }),
    { accessToken: "access123", refreshToken: "refresh123", type: "recovery", error: null },
  );
});

test("reads recovery sessions from query parameters as well", () => {
  assert.deepEqual(
    parseAuthCallback({
      hash: "",
      search: "?access_token=access123&refresh_token=refresh123&type=recovery",
    }),
    { accessToken: "access123", refreshToken: "refresh123", type: "recovery", error: null },
  );
});

test("recognizes expired-link errors in query parameters", () => {
  assert.deepEqual(
    parseAuthCallback({ hash: "", search: "?error=access_denied&error_code=otp_expired&type=recovery" }),
    { accessToken: null, refreshToken: null, type: "recovery", error: "otp_expired" },
  );
});
