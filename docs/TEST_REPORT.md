# Verification results

Local Windows run on the integration/full-stack branch. The run used Python 3.13, Node 25, Chromium and synthetic data. These results do not establish production readiness.

| Check | Result | Evidence |
|---|---|---|
| FastAPI and financial services | PASS | 115 pytest tests including tool execution, ownership, wallet reconciliation, assessment progression, low income and reserve protection, reading progress and schema structure |
| Original intelligence backend | PASS | 7 tests in tests/test_intelligence.py |
| Root and workspace JS | PASS | 13 root and 11 workspace Node tests |
| TypeScript and Vite build | PASS | npm run build produced dist. Nonfatal third-party use-client directive warnings |
| Root Playwright | PASS | 13 tests including mobile widths, keyboard, lessons, quiz, preview, historical intelligence and readiness |
| Workspace Playwright | PASS | tests/workspace.mjs exercised synthetic entry, readiness, reading progress, comparison navigation, job loss for three months, ₹47 purchase, ₹3 credit and repeat, virtual plan creation, spending categories, readiness comparison, crash chart, five answers, reload, 390px overflow and page errors |
| Additional controls | PASS | Browser smoke changed demo income, verified after refresh, renamed and removed the test chat and signed out. The server was restarted with a fresh synthetic profile afterwards |
| Acceptance prompts | PASS | backend/tests/test_workspace.py executed the 13 feature and orchestration prompts plus six refusal prompts from tests/acceptance.json against the central agent in deterministic mode. The four-tool flow, life decision retry, market decision, ₹7,000 value, ₹3,000 loss, 42.86% recovery and ten-year contributions were checked |
| Live Gemini | PASS | gemini-3.5-flash-lite called get_financial_readiness through the SSE chat path. Earlier model rejected by provider. Other capabilities have deterministic coverage, not exhaustive live model verification |
| Live Sarvam | PASS | tests/voice.mjs generated English audio, used a fake Chromium microphone, transcribed with Saaras, sent the question, and observed playback start with Bulbul. Repeating capture can repeat words. Real microphone, subjective audio quality and every language combination remain untested |
| Security | PARTIAL | Invalid and missing token, cross-user ownership, duplicate operations, six refusal cases and structural RLS tests passed. No configured secret matched scanned source or dist files. Two pattern matches were deliberate redaction fixtures in the central-agent tests. Remote enforcement untested |
| Supabase | BLOCKED | JWKS and REST discovery returned HTTP 200. Zero-row probes for all 27 expected tables returned HTTP 404 PGRST205 including retries after transient timeouts. No remote data changes performed. No live sign-in, RLS, persistence or migration success claimed |

The tests use the existing project suites plus integration assertions. The root Playwright equity assertion now targets its named article because the amount appears three times. Authenticated assessment tests now supply the owner's token and check unauthorized access. The migration suite checks all 19 migrations. Run commands are in README.md. Official speech references are [Saaras REST](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api), [Bulbul](https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul) and [Mayura](https://docs.sarvam.ai/api/api-guides-tutorials/models/mayura).
