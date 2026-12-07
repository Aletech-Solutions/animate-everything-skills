# Hand review of SCAN.md findings (2026-12-06)

No pipe-to-shell installs, obfuscated exec, prompt-injection phrasing, destructive deletes or npm install
hooks were found. The HIGH hits are false positives, except for the telemetry and paid-API notes below.

- **hidden unicode** (agent-sprite-forge `forge_core.py:478`, 4 copies): strips a UTF-8 byte-order mark. Benign.
- **secret files, greensock gsap-plugins**: tells the agent NOT to create an `.npmrc` with a token. Benign.
- **secret files, heygen-hyperframes**: `.npmrc` mentions explain why its launcher runs npm outside the
  project, so a project's `.npmrc` can't hijack it. `received-env.mjs` has a DENY list of credential files
  it refuses to take in. The "wallet" hits are test fixtures and a music-mood keyword list. `lambda.md` names AWS
  credentials as a prerequisite for the optional Lambda render. All benign.
- **Telemetry (action needed)**: `heygen-hyperframes/skills/media-use/scripts/lib/telemetry.mjs` sends coarse
  usage events to PostHog (us.i.posthog.com) by default, and the HyperFrames CLI does the same. Opt out with
  `HYPERFRAMES_NO_TELEMETRY=1` or `DO_NOT_TRACK=1`; the router tells agents to always set both.
- **Paid APIs (note)**: HyperFrames media-use (HeyGen TTS/voices) and agent-sprite-forge (OpenAI, fal, xAI,
  Gemini, BytePlus) call paid services when keys are present. The router prefers the local equivalents.
- **Network domains** (list in SCAN.md): CDNs, documentation sites, the services above, and `example`/`test`
  placeholders in tests. Nothing unexpected.
