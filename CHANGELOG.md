# Changelog

## v0.16.6 — 2026-12-31

- Explain how to inject the master password at launch and protect process environments, legacy files and backups. Recommend trusted certificates and verified TLS for remote connections.
- Documentation and release metadata only. Runtime behavior and governance are unchanged.

## v0.16.5 — 2026-12-29

- Reject empty, null or undecodable JSON reads with an explicit API error. Keep legitimate empty write acknowledgements.
- Route malformed nonempty write responses through the existing uncertain-outcome path.
- Reject unreadable pages during Link pagination and preserve APIC refusal and refresh handling.

## v0.16.4 — 2026-12-29

- Add bounded `secret set --stdin` input, retain hidden prompts and legacy `--value` compatibility, and warn about command-line exposure on stderr. Reject invalid or conflicting stdin before unlocking the credential store.
- Default current setup examples to TLS certificate verification and clarify encrypted-store scope and legacy plaintext cleanup.
- Clarify current audit persistence boundaries and retain historical verification evidence.

- Add layered PR/push CI, weekly full/compatibility runs, and full release checks with verified wheel artifacts.

## v0.16.3 — 2026-12-27

- Fixed MCP execution errors and undetermined outcomes being serialized with `isError=false` after governance completed.
- Explicitly marked legacy list/text error results so audit keeps `error/unknown`, ordinary per-item business errors remain successful, and failed calls cannot acquire false undo records. Existing authorization, durable intent and budget behavior remain in place.
- Added direct and real stdio regressions covering one execution/one audit intent, raw result contracts and failure/unknown/success boundaries.

- Recorded reporter acceptance of nonzero ingress, distinct egress-drop fields and explicit statistics-clear metadata on selected real samples.

## v0.16.2 — 2026-12-12

- Recorded reporter-scoped 0.16.1 APIC historical statistics verification and access/session observations; remaining coverage is explicitly limited.

## v0.16.1 — 2026-12-10

- Recorded December 4/9 user validation with explicit environment and scope limits.
- Added separate direct-DN five-minute historical port statistics; preserved native intervals and values, with unknown/failed probes explicit. Down-port speed is not presented as negotiated speed.

## v0.16.0 — 2026-12-02

### Added
- Three read-only ACI tools and audited CLI commands: paged fabric nodes,
  physical interfaces and port detail with separate admin/oper state,
  operational/configured speed and native error/drop counters (issue #1).
  Missing/failed counter probes remain explicit; integer strings are retained.
  vPC/FEX member resolution is not inferred. Not yet live-verified.

## v0.15.1 — 2026-11-08

- Clarified the searchable display name with Cisco Meraki, Catalyst and ACI while retaining Arista and UniFi coverage. Install IDs and API behavior are unchanged.
- Kept the network-controller line active based on real Cisco ACI/APIC feedback in issue #1.
- Isolate audit and undo state per test so governed write tests pass on hosts where the operator home is not writable.
- Keep the APIC loopback test stand-in out of the system HTTP proxy; production controller proxy behavior is unchanged.

## v0.15.0 — 2026-10-30

### Security and observability (BREAKING)
- **BREAKING:** Writes now require a durable audit intent before contacting the upstream platform. If the audit database cannot accept the intent, the write fails closed; a failed final audit update leaves an unresolved `pending` intent.
- Real writes now commit a durable `pending` audit intent before the upstream call. If audit storage is unavailable, the write does not start; a failed final update leaves a visible pending intent and blocks further writes in that process.
- Audit rows retain outcome metadata instead of full business responses. `AIOPS_WORKFLOW_ID` links calls across a workflow; optional `AIOPS_TELEMETRY=1` emits metadata-only JSON events and `AuditEngine.health()` reports audit failures and pending intents.


## v0.14.0 — 2026-10-15

### Fixed
- The MCP server moved from a top-level `mcp_server` package to
  `fabric_aiops.mcp_server`. Every AIops tool used to ship its own top-level
  `mcp_server`, so installing two of them into one environment merged the two
  into one package: `fabric-aiops-mcp` could start another tool's server, and
  `fabric-aiops undo` wrote audit and undo rows into the other tool's home
  directory. Installs through `uvx`, the Claude Code plugin or the OpenClaw
  bundle were isolated and unaffected. The `fabric-aiops-mcp` command is
  unchanged; only code that imported `mcp_server` directly must now import
  `fabric_aiops.mcp_server`.

## v0.13.0 — 2026-10-15

### Added
- MCP tool annotations derived from each tool's governance `risk_level`, so
  clients can gate approval from `tools/list` alone. `low` tools advertise
  `readOnlyHint: true`; every other tool advertises `readOnlyHint: false` and
  `destructiveHint: true`. The `medium` tier includes deletes and hard
  power-offs, so a tool is never advertised as non-destructive on the strength
  of its tier. `idempotentHint` only repeats an explicit declaration. The exact
  level is published in `_meta` under `io.github.AIops-tools/riskLevel`. These
  are hints for the client; audit and undo are unchanged.

## v0.12.1 — 2026-10-13

### Fixed
- **`aci_endpoint_trace` reported a false "the endpoint may have moved" for every
  vPC-learned endpoint** (issue #1). APIC 5.3(2f) records such an endpoint's
  `fabricPathDn` on one member leaf (`paths-301/pathep-[vpc_x]`) while the formed
  relation names the pair (`protpaths-301-302/pathep-[vpc_x]`); an exact string
  comparison read that as a disagreement. A member-leaf path in the same pod,
  with the same endpoint, now matches. Paths behind a FEX are deliberately not
  excused (no FEX sample yet — the pairing APIC records there would be a guess). New
  field `endpoint.recordedPathMatch`: `exact` / `vpc-member` / `differs` / null.
  A real `differs` stays a medium finding but no longer asserts a move — the two
  records disagreeing does not show one. Tested against the reporter's real vPC
  response (`tests/fixtures/aci/09-endpoint-vpc.json`); this comparison had no
  test before.

## v0.12.0 — 2026-09-21

### Added
- **Cisco ACI (APIC) platform, read-only** — requested on issue #1. ACI's two
  axes (tenant → VRF → bridge domain → EPG, and pod → node → interface) do not
  fit organization → network → device, so an `aci` target maps **no** canonical
  operation (the existing tools answer it with a teaching error) and gets three
  ACI-native tools that take ACI references:
  - `aci_endpoint_trace` / `aci trace --mac|--ip` — the endpoint's static path:
    attachment (pod / leaf / interface or vPC) → EPG → BD → VRF → the EPG's
    contracts → filter entries, plus faults whose DN names the EPG or the
    attachment interface, as candidates. Not a reachability test, and it says so.
  - `aci_epg_segment` / `aci segment TENANT APP EPG` — the same chain from an EPG.
  - `aci_faults_list` / `aci faults` — faults worst severity first, one query per
    level so the order is exact; delegated records counted apart.
  Built and tested against real, anonymized APIC responses from the reporter's
  production fabric (`tests/fixtures/aci/`), with the query and login mechanics
  taken from Cisco's own SDK. Links are followed through the relation APIC
  resolved (`tDn`), so cross-tenant references into `common` work; tag relations
  in `missing-target` never count against the attachment; a cleared fault's
  description is flagged as historical. Session: `aaaLogin` cookie, refreshed at
  half its lifetime, one re-login on 401/403 (APIC reports expiry as 403), and a
  403 that survives a fresh login is reported as a privilege problem. A refused
  login is not retried for 60 s, so a changed password cannot become one password
  attempt per read. A contract or filter APIC does not return is "rules unknown"
  (`contracts.complete: false`), never "no rules".

### Fixed
- The read-boundary sanitiser replaced anything nested deeper than 8 levels with
  `null`, silently. Nothing reached that depth before; the ACI trace's contract
  filter rows sit at depth 9, and came back as `null` — a permit rule rendered as
  no rule. The bound is now 16, pinned by a test on that field.
- `doctor` probes an ACI target with an APIC tenant read. The generic
  `orgs.list` probe would have raised "not supported", which `doctor` prints as
  "Connect … failed" against a healthy APIC.

## v0.11.5 — 2026-09-17

### Fixed
- The truncation row asserted a literal `devices` key for every bounded read; the envelope
  key names what was listed (`alerts`, `topApplications`, `worst`, `driftedNetworks`,
  `undos`), so a model looking for `devices` in `network_alerts` would find none and could
  report the network has no alerts.

## v0.11.4 — 2026-09-16

### Fixed
- Connections opened by the CLI were never closed at exit. `cli/_common.get_connection` builds
  a connection manager, returns only the connection and drops the manager, and the registry the
  atexit hook reads held managers weakly — so the manager was collected and the hook found
  nothing to close. Nothing server-side leaked, because closing a local socket is all this
  tool's teardown does, but the hook could not tell "nothing to close" from "everything was
  collected", and a teardown that ever does more would have been skipped just as silently. The
  registry now holds a strong reference, pinned by a test that drops the manager the way the
  CLI does.

## v0.11.3 — 2026-09-15

### Fixed
- CLI commands that read the engine without calling an MCP tool now write an
  audit row, as every MCP call does: they run through the same `@governed_tool`
  harness, budget and runaway guard included. Before, an operator's CLI reads
  left no trace in `audit.db`, contrary to the documented guarantee that MCP
  and CLI are audited alike. A test fails if any engine command escapes it.

## v0.11.2 — 2026-09-12

### Changed
- **The ClawHub bundle plugin moved from `@aiops-tools/fabric-aiops` to
  `@zw008/fabric-aiops`**, matching the publisher the skill has always been under.
  ClawHub cannot move a package between scopes — the scope is the publisher
  identity — so this is a republish under the new name; the old name is
  withdrawn. Install with:
  `openclaw plugins install clawhub:@zw008/fabric-aiops`. Nothing about the Python
  package, the CLI, the MCP server or the Claude Code plugin changes.

## v0.11.1 — 2026-09-12

### Added
- **The OpenClaw install path is documented.** The ClawHub bundle channel went
  live but neither the README nor this skill said how to install from it:
  `openclaw plugins install clawhub:@aiops-tools/fabric-aiops`. States the `uvx`
  prerequisite (without it the skill installs but reports `Visible to model:
  no`) and that the MCP server is pinned to this exact release.
- **Where an exported master password lives** is now stated next to the
  instruction to export it: readable by every process the shell starts, and
  kept in shell history.

## v0.11.0 — 2026-09-12

### Added
- **Installable as a Claude Code plugin.** `.claude-plugin/plugin.json` plus a
  root `.mcp.json` make this repo a plugin, so `/plugin install fabric-aiops@aiops-tools`
  delivers the skill and registers the MCP server in one step. The server is
  pinned to the exact package version the manifest declares, so an audit row
  stays traceable to the code that produced it. Nothing about the tool itself
  changed — the CLI and the standalone MCP server work exactly as before.
- **Installable from ClawHub as an OpenClaw bundle plugin** (`@aiops-tools/fabric-aiops`): one install delivers the skill *and* its MCP
  server, pinned to this exact release. `clawhub.ai/plugins`.

### Fixed
- **The skill was invisible to the model in OpenClaw.** Its metadata
  declared `requires.config` (OpenClaw reads that as config *keys*, not file
  paths, so it can never be satisfied), `requires.env` and `requires.bins`
  naming our own CLI — which a plugin user never has on PATH — plus a
  `primaryEnv` that turned a config path into an API-key prompt. Measured on
  OpenClaw 2026.6.35: `Visible to model: no`. It now requires
  `anyBins: [fabric-aiops, uvx]` — either one suffices — with every variable kept
  in `optional.env` (still declared, no longer a load gate), which the same
  command reports as `Visible to model: yes`.
## v0.10.0 — 2026-08-10

### Fixed
- **An undetermined outcome no longer exits as a plain failure.** A write whose response was lost carries *both* `error` and `outcomeUnknown`, and the harness deliberately judges unknown first when writing the audit row — the change may have taken effect, so a blind retry could apply it twice. The CLI guard judged `error` first, so the audit said "may have taken effect" while the exit status told a script it had not happened. The two layers now agree (exit 2, not 1), and a test pins the ordering so it cannot silently flip back.

## v0.9.0 — 2026-08-03

### Fixed
- **`undo apply` replays against the target the original write ran on.** It dispatched the inverse against whatever target the *caller* named — in practice the config's first entry — while the write's own target sat unused in the undo record. On a multi-target config the inverse therefore ran against the wrong host; it only looks harmless because the resource usually is not there, but two hosts holding the same name and the inverse **succeeds on the wrong one, silently**. An explicitly named target still wins. Line-wide: all 24 copies had the identical defect. Caught live in container-host-aiops, where a stop recorded against a Podman target replayed against a Portainer one.

## v0.8.0 — 2026-08-02

### Changed (BREAKING)
- **Requires MCP SDK 2.0** (`mcp[cli]>=2.0,<3.0`). `mcp.server.fastmcp` no longer exists in 2.0; the server is now built with `MCPServer` and reports its package version in the stdio handshake.

### Fixed
- **`undo apply` works from the CLI.** Every write tool is imported lazily inside its own CLI command, so a CLI-driven undo ran in a process where the inverse tool was never registered and failed with "inverse tool is not registered" — for every write tool. Only the MCP entry point, which imports the whole server, worked. Found while live-verifying against a real cluster.
- **An undetermined outcome is audited `unknown`, not `ok`.** The harness only classified a result as undetermined when the payload *also* carried an `error` key, so a write that looked successful but had not been confirmed was recorded as a success.
- Docs: records what a real standalone UniFi Network Application 10.4.57 shows about authentication — the classic endpoints are real under cookie auth, but the `X-API-KEY` Integration API 404s there and keys cannot be minted headlessly. **No code change**: the fix direction is still unproven without a UniFi OS console.


## v0.7.0 — 2026-07-21

### Changed (BREAKING)
- **Removed the authorization layer** — read-only mode, the approver gate, and rules.yaml deny are gone. The skill no longer decides read vs write; that is the agent's judgement or the connecting account's permissions. `<PREFIX>_READ_ONLY` now has no effect (a startup warning is logged); `<PREFIX>_AUDIT_APPROVED_BY`/`_RATIONALE` are optional audit annotations.
- The retained guarantee is **unbypassable audit over MCP and CLI alike** — no unaudited entry point. Harness = audit + runaway safety guard + undo + sanitize; `risk_level` is a descriptive audit label, not a gate.

See RELEASE_NOTES.md for tool-specific changes.


## v0.6.0 — 2026-07-20

### Fixed
- **`bind_network_to_template` refuses a bind that would destroy config it cannot restore.** Binding overwrites the network's VLAN configuration, and the undo only ever restored the binding *pointer* — so it reported success while the original VLANs were gone.
- Harness: a write whose response is lost is audited `status=unknown`, not `error` — it may have taken effect. Undo tokens gain `effectVerified` (undo.db migrated in place).
- Harness: a dry-run no longer records an undo token, and no longer requires a named approver. Guards now run on the preview path.
- Truncated strings end in an ellipsis instead of being cut silently; error messages are capped at 800 chars, not 300.

See RELEASE_NOTES.md for the full detail.

## v0.4.0 — 2026-07-17

### Added
- **New:** UniFi controller platform (4th: Meraki/Catalyst/CVP/UniFi).
- **Undo executor**: `undo list` / `undo apply <id>` (CLI + MCP) — apply a recorded replayable inverse; the dispatched inverse is re-gated by its own risk tier; single-use, dry-run, double-confirm, both wrapper + inverse audited.

## v0.3.0 — 2026-07-16

### Fixed
- **`secrets.enc` now follows `FABRIC_AIOPS_HOME`** (secretstore hardcoded the real
  home directory; config/audit/undo already relocated — found in live verification).
- **Audit fidelity**: failures sanitized into `{"error": ...}` results by the MCP error
  layer are now audited as `status=error` (they previously read as `ok`, hiding failed
  attempts from exception reports), and no undo is recorded for a call that failed.
- **New controller platforms: Cisco Catalyst Center and Arista CloudVision Portal (CVP)** alongside Meraki — one tool, platform registry; unsupported ops fail fast with a teaching error (see the support matrix in README).
- Catalyst token auth with automatic refresh-on-401.
- Undo replay fix: `remove_device_from_network` now accepts a `serials` list, so `claim_devices_into_network`'s undo descriptor is replayable.

### Tests
- `doctor` and the `init` wizard are now fully covered (previously ~10–20%); plus a
  regression test for the sanitized-failure audit status.

## (merged into v0.3.0)

### Added

- **Two new controller platforms** alongside Meraki, per the platform-registry
  architecture (registry entries + request/response adaptation — zero new
  ops/CLI/MCP surface):
  - **`catalyst` — Cisco Catalyst Center** (formerly DNA Center), read subset:
    sites stand in for canonical organizations/networks (`/dna/intent/api/v1/site`,
    `site-health`), device inventory + health (`network-device`, `device-health`),
    issues → network alerts (P1→critical, P2→warning, P3/P4→info), per-device
    interface stats → switch ports (by device uuid), and aggregate
    `client-health` / per-MAC `client-detail` for clients. Auth is a short-lived
    (~1 h) session token: the stored secret is `username:password`, exchanged via
    `POST /dna/system/api/v1/auth/token` (HTTP Basic) for an `X-Auth-Token`
    that is auto-refreshed once on a 401 and the request retried.
  - **`cvp` — Arista CloudVision Portal**, read subset: containers stand in for
    canonical organizations/networks (`/cvpservice/inventory/containers`,
    `getContainerInfoById.do`), device inventory with the
    `complianceCode`/`complianceIndication` config-drift signal
    (`/cvpservice/inventory/devices`), events → network alerts
    (`getAllEvents.do`), users → org admins. Auth is a service-account token
    (`Authorization: Bearer`).
- **Canonical-op layer**: `Platform` descriptors now declare per-key
  `PathSpec` path templates (all interpolated segments percent-encoded through
  the central `seg()` helper) plus response adapters; the ops layer resolves
  canonical keys (`orgs.list`, `networks.alerts`, `devices.update`, ...)
  through the target's platform. Ops a platform does not map raise a teaching
  `PlatformUnsupported` ("not supported on X yet — open an issue or PR"),
  never a silent no-op; **writes are Meraki-only today** and fail fast before
  any controller call on catalyst/cvp.
- `init` wizard gains a platform choice with per-platform base-URL, default
  scope-id, and secret prompts; `doctor` probes each target with the canonical
  top-of-hierarchy read (organizations / sites / containers) and reports the
  platform's own vocabulary.
- Tests: 70 new (catalyst session-token flow incl. refresh-on-401, path
  building with hostile ids, response normalisation for every mapped canonical
  key on both new platforms, unsupported-op/write teaching errors, cross-platform
  doctor probe). 134 total.

### Notes / known deferrals

- Catalyst Center and CVP list endpoints are fetched as one bounded page (no
  Link-header pagination on those platforms); deep pagination is deferred.
- CVP configlet-content retrieval and compliance re-check triggers, and
  Catalyst Center per-client listing, are deferred (would need new surface).
- Both new platforms are **preview / mock-validated only** — modelled from the
  public API shapes, not verified against a live controller.

## v0.2.0 — 2026-07-13

Security-hardening release from a line-wide code review.

### Changed (behavior)
- **Secure by default**: with no `rules.yaml`, high/critical operations now require a
  named approver (`FABRIC_AUDIT_APPROVED_BY`). A fresh install no longer allows
  destructive writes unattended; `init` seeds a starter `rules.yaml` you can edit,
  and an operator-authored rules file is honoured as-is.
- `__version__` is now single-sourced from package metadata (the previous release
  self-reported a stale version string).
- Sanitize docs no longer overstate scope: it strips control/format characters and
  truncates; semantic prompt-injection resistance must come from the consuming agent.

### Fixed
- All controller API paths percent-encode agent-supplied segments via a central helper (34 sites).
- `init` gains an explicit TLS-verification prompt (default ON).
- Governance docstrings no longer reference a sibling tool.
- Cached HTTP clients are closed at process exit.

### Tests
- Governance persistence is now tested against REAL `audit.db`/`undo.db` files
  (write → audit row + inverse undo row with captured prior state).
- The CLI confirmed-write path (dry-run / double-confirm / governed execution) is
  covered end-to-end.
- `pytest-cov` added to the dev dependencies.

## v0.1.2

- Fix: `FABRIC_AIOPS_HOME` now also relocates `config.yaml` (was hardcoded to `~/.fabric-aiops`).
- Fix: **CLI writes are now audited + undo-recorded** via the governance path — previously only the MCP tools recorded audit/undo; CLI `manage`/`remediate`/etc. writes now go through the same `@governed_tool` layer (they keep their dry-run + double-confirm). CLI write output is now the governed JSON result. No API/tool changes.


## v0.1.1

- Fix: governance env-var prefix `ENDPOINT_*` → `FABRIC_*` (operator budget/policy/audit overrides like `FABRIC_MAX_TOOL_CALLS`, `FABRIC_POLICY_DISABLED`, `FABRIC_AUDIT_APPROVED_BY` now take effect; the v0.1.0 harness read the wrong namespace). No API or tool changes.


All notable changes to fabric-aiops are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/); this project uses semantic
versioning (currently 0.x preview — the API may change).

## [0.1.0] — 2026-07-13

Initial preview release: governed AI-ops for network fabrics managed through the
**Cisco Meraki Dashboard API** (organizations → networks → devices) with a
bundled governance harness. **Mock-validated only — not verified against a live
Meraki organization.** Community-maintained; not affiliated with Cisco/Meraki.

### Added

- **Multi-platform connection layer** — a `platform` registry (`fabric_aiops.platform`)
  keyed by name so future controllers (Catalyst Center, Arista CVP) can register a
  descriptor without touching the ops/CLI/MCP layers. Only **meraki** is
  registered in v0.1. Handles `Authorization: Bearer` / `X-Cisco-Meraki-API-Key`
  auth, `Link`-header pagination, and injection-safe response normalisation.
- **32 governed MCP tools**, every one wrapped with `@governed_tool`:
  - **Overview** — `overview` (org networks + device status/product rollup).
  - **Organizations** — `org_list`, `org_get`, `org_licensing`, `org_admins`,
    `org_device_statuses`, `org_api_requests`.
  - **Networks** — `network_list`, `network_get`, `network_vlans`,
    `network_alerts`, `network_traffic`.
  - **Devices** — `device_inventory` (by model MX/MS/MR/MV/MG), `device_status`,
    `device_uplinks`, `switch_ports`, `wireless_ssids`.
  - **Clients** — `client_list`, `client_get`, `client_usage`,
    `client_connectivity`.
  - **Health (flagship)** — `uplink_loss_and_latency_rca`, `network_health_score`,
    `config_template_drift`.
  - **Remediation (writes)** — `reboot_device` (high), `blink_device_leds` (low),
    `update_device` (medium), `update_network_vlan` (medium),
    `claim_devices_into_network` (high), `remove_device_from_network` (high),
    `bind_network_to_template` (high), `unbind_network_from_template` (high).
- **Guarded writes** — every write supports a `dry_run` preview and (at the CLI)
  double confirmation. Mutating/reversible writes fetch the **real before-state**
  and record a faithful inverse undo descriptor.
- **Bundled governance harness** (`fabric_aiops.governance`) — audit log, policy
  engine, token/runaway budget guard, undo-token recording, graduated risk tiers,
  prompt-injection `sanitize`. State under `~/.fabric-aiops/` (relocatable via
  `FABRIC_AIOPS_HOME`).
- **Encrypted secret store** — Meraki API keys in `~/.fabric-aiops/secrets.enc`
  (Fernet + scrypt); legacy `FABRIC_<TARGET>_APIKEY` env fallback + `secret
  migrate`.
- **CLI** — `init` wizard, `overview`, `org`, `network`, `device`, `client`,
  `health`, `remediate`, `secret`, `doctor`, `mcp`.

### Known limitations

- Preview / mock-only: Dashboard API paths need live verification.
- Coverage is a curated subset of the Dashboard API; open an issue/PR for gaps.

[0.1.0]: https://github.com/AIops-tools/Fabric-AIops/releases/tag/v0.1.0
