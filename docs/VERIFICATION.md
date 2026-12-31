# Live verification

## Deployment guidance — v0.16.6 (2026-12-31)

Explain how to inject the master password at launch and protect process environments, legacy files and backups. Recommend trusted certificates and verified TLS for remote connections.

Documentation review only. The examples describe deployment choices. They do not change defaults, enforce access controls or establish new live verification. Runtime and governance code are unchanged.

References include [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

## Response integrity — v0.16.5 (2026-12-29)

Reject empty, null or undecodable JSON reads with an explicit API error. Keep legitimate empty write acknowledgements. Route malformed nonempty write responses through the existing uncertain-outcome path. Reject unreadable pages during Link pagination and preserve APIC refusal and refresh handling.

Local regressions in `tests/test_response_integrity.py` exercise HTTPX response decoding with a mock transport. No new live deployment verification is claimed. These checks cover the tested paths and do not validate every upstream response schema.

References include [HTTP 204 semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.5), [JSON syntax](https://www.rfc-editor.org/rfc/rfc8259.html#section-2). The decision to require data for a JSON read is a client contract.

## Local test rerun (2026-11-08)

The APIC loopback stand-in was reached through the host's macOS system HTTP
proxy and returned 502 without receiving a request. Its test fixture now sets
`NO_PROXY` for loopback, leaving the production controller client's proxy
behavior unchanged. The full suite passed (613 tests); Ruff and Bandit reported
no Medium or High findings. No live controller was added by this rerun.

A separate restricted-home rerun exposed five governed write tests that tried
to create the audit database under the operator's home. The test suite now
binds audit and undo state to a per-test temporary home. A regression verifies
that a real governed write leaves its audit row there. The suite passes without
a pre-set `FABRIC_AIOPS_HOME` (614 tests); Ruff and Bandit report no Medium or
High findings. The production fail-closed audit behavior is unchanged.

`fabric-aiops` is exercised by a test suite that runs no real controller
(`uv run pytest`). The maintainer has not independently validated the five platforms end-to-end
against live controllers. A reporter has verified selected ACI reads on APIC;
other platforms and untested cases remain unverified. The ACI reads are the one part
whose tests run on **real controller responses** (see [Cisco ACI](#cisco-aci--built-from-real-apic-responses-2026-09-21)).

This document defines exactly what a live verification run must cover, and the
criteria for calling a platform live-verified. It is deliberately checklist-shaped
so the result is reproducible and auditable — not a subjective "seems fine".

**Verification is per platform.** A green run against a Meraki organization says
nothing about Catalyst Center, CVP, or UniFi: each platform is a separate
registry descriptor (path templates + response adapters), and the adapters are
exactly what a live run tests. Record which platform you verified.

## What the mock suite already guarantees

- Every module imports; the CLI builds; every MCP tool carries the
  `@governed_tool` harness marker (`tests/test_smoke.py`).
- The three flagship analyses are unit-tested against synthetic telemetry:
  `uplink_loss_and_latency_rca` (threshold ranking + cause/action mapping),
  `network_health_score` (composite scoring with every component shown), and
  `config_template_drift` (per-setting deviation against a bound template).
- The platform registry resolves canonical operations per platform, and an
  operation a platform does not map raises the teaching "not supported on
  `<platform>` yet" error rather than silently no-op'ing.
- Reversible writes (`update_device`, `update_network_vlan`,
  `claim_devices_into_network`, `remove_device_from_network`,
  `bind_network_to_template`, `unbind_network_from_template`) fetch a
  before-state and record the correct inverse undo descriptor against a mocked
  connection; `reboot_device` and `blink_device_leds` declare no undo.
- Agent-supplied ids (org / network / serial / VLAN) are percent-encoded before
  entering a URL path.
- Governance persistence: audited rows land in the SQLite audit DB. The harness
  authorizes nothing — there is no read-only, deny-rule, or approver gate to test.

What it does **not** guarantee: that the controller API paths, response field
names, pagination, rate-limit behaviour, and auth handshakes match a real
controller build. For Catalyst Center specifically, the
`POST /dna/system/api/v1/auth/token` exchange and the 401 auto-refresh are
untested against a real appliance; for UniFi, the API-key header and the
`/proxy/network` base-URL prefix on a UniFi OS console are untested.

## Prerequisites for a live run

A reachable controller for the platform under test, and a credential with
least privilege for that platform:

| Platform | Needs |
|----------|-------|
| `meraki` | An organization (a lab/test org preferred) and an API key. Read-only is enough for sections 1-3; the write checks need write scope. |
| `catalyst` | A Catalyst Center appliance and a `username:password` with read scope (reads only — no writes are mapped). |
| `cvp` | A CloudVision Portal instance and a service-account token with read scope (reads only). |
| `unifi` | A UniFi Network controller or UniFi OS console (Network Server 9.0+ for API keys) and an API key. Reads plus the device-restart write. |

You also need a **throwaway device and a throwaway network** you are willing to
rename, reclaim, remove, and rebind. Never verify against a production branch.

```bash
uv tool install fabric-aiops
fabric-aiops init            # encrypted secret store, TLS verify on by default
```

## Verification checklist

Tick every box for the platform under test. A box that cannot be ticked is a
verification gap — record it, do not silently pass. Boxes for operations a
platform does not map should be marked **n/a (unmapped)**, and the teaching
error confirmed instead (section 6).

### 1. Connectivity and auth (the fastest live gate)
- [ ] `fabric-aiops doctor` → all green (config, encrypted secret store, and a
      real reachability probe against the controller).
- [ ] For `catalyst`: the token exchange succeeds, and an expired token
      auto-refreshes once on 401 rather than failing the call.
- [ ] For `unifi` on a UniFi OS console: the `/proxy/network` base-URL prefix
      resolves — reads succeed without hand-editing paths.

### 2. Reads return real, well-shaped data
- [ ] `fabric-aiops overview` → network count and device status/product rollup
      match the controller dashboard.
- [ ] `fabric-aiops org list` / `fabric-aiops org get` → the real organizations
      (or the platform's stand-in: Catalyst sites, CVP containers, UniFi sites).
- [ ] `fabric-aiops network list` and `network get <networkId>` → the real
      networks with populated ids and names.
- [ ] `fabric-aiops device inventory` → the real devices; `--model` filtering
      returns the expected model family.
- [ ] `fabric-aiops device status <serial>` and `fabric-aiops device uplinks` →
      availability and per-uplink state match the dashboard.
- [ ] `fabric-aiops network vlans <networkId>`, `network alerts <networkId>`,
      `network traffic <networkId>` → real values; no crash on missing fields.
- [ ] `fabric-aiops client list` / `client get` / `client usage` /
      `client connectivity` → real clients with plausible usage figures.
- [ ] `fabric-aiops org licensing`, `org admins`, `org device-statuses`,
      `org api-usage` → match the dashboard.
- [ ] Pagination: an org large enough to page returns the **full** set, not just
      the first page.

### 3. The flagship analyses hold up against real telemetry
- [ ] `fabric-aiops health uplink-rca` → the ranked uplinks match what the
      dashboard shows as degraded; the cited loss/latency numbers agree with the
      controller's own graphs; the cause/action mapping is defensible.
- [ ] `fabric-aiops health uplink-rca --loss-pct 2 --latency-ms 100` → tightening
      thresholds pulls in more uplinks, in the expected order.
- [ ] `fabric-aiops health score` → the worst-scoring network is one operators
      independently agree is worst; every deduction is traceable to a real
      device/uplink state.
- [ ] `config_template_drift` against a real template and its bound networks →
      the flagged settings are genuinely drifted (spot-check two in the
      dashboard), and an in-compliance network is reported clean.

### 4. A reversible write + its undo (governance closes the loop)
- [ ] `fabric-aiops remediate update-device <serial> '{"name":"<new>"}' --dry-run`
      → prints the exact API call, changes nothing.
- [ ] Same without `--dry-run` → the dashboard shows the new name; the result
      carries an `_undo_id`; a row lands in `~/.fabric-aiops/audit.db`.
- [ ] `fabric-aiops undo list` then `undo apply <id>` → the **prior** name is
      restored (proves the before-state was fetched, not guessed).
- [ ] `fabric-aiops remediate update-vlan <networkId> <vlanId> '{...}'` then
      `undo apply` → the prior VLAN attributes come back.
- [ ] `fabric-aiops remediate claim <networkId> <serial>` then `undo apply` →
      the device is removed from the network again; and the reverse pair
      (`remediate remove` → `undo apply`) re-claims it.
- [ ] `fabric-aiops remediate bind <networkId> <templateId>` then `undo apply` →
      the network returns to its **captured** prior binding (unbound, or bound
      to the prior template — not a guess).

### 5. Irreversible writes are honest about it
- [ ] `fabric-aiops remediate reboot <serial> --dry-run` → previews only;
      without `--dry-run` the device actually reboots, the audit row records the
      before-state, and **no** undo descriptor is declared.
- [ ] `fabric-aiops remediate blink-leds <serial> --duration 20` → the LEDs
      actually blink (low risk, no confirmation), and no undo is declared.

### 6. Unmapped operations teach instead of failing silently
- [ ] On `catalyst` / `cvp`, a write (e.g. `remediate update-device`) returns the
      "not supported on `<platform>` yet" error and performs **no** API call.
- [ ] On `unifi`, `remediate reboot` works (the one mapped write) while the other
      writes return the teaching error.

### 7. Audit is unbypassable — both entry points
- [ ] Run a `high`-risk write (e.g. `remediate reboot`, `remediate bind`) over MCP
      and the same op over the CLI; confirm **both** land a row in `audit.db`, and
      that `FABRIC_AUDIT_APPROVED_BY` / `FABRIC_AUDIT_RATIONALE`, when set, appear on
      the row (recorded, never required — the skill authorizes nothing).
- [ ] A tight poll loop trips the runaway budget guard rather than burning the
      controller's API rate limit.
- [ ] Relocation works: with `FABRIC_AIOPS_HOME` set, `audit.db`, the undo store,
      and `secrets.enc` all land under that directory.

### 8. Cleanup
- [ ] The test device is back in its original network with its original name and
      binding; the test VLAN's attributes are restored; every step above appears
      in the audit DB.

## Criteria to consider a platform live-verified

1. Every applicable checklist box is ticked against a real controller, and the
   **platform and version are recorded** (e.g. "verified against Meraki
   Dashboard API v1, <date>"). Boxes marked n/a must cite the unmapped
   operation.
2. Any path, field-shape, pagination, or auth mismatch found during the run is
   fixed and covered by a regression test.
3. The run is written up with the date and package version, matching how the
   product line records its other live-verified tools.

Verifying one platform does **not** clear the others — each is claimed
separately.

## Notes for maintainers

- `fabric-aiops doctor` is the single fastest live entry point; start there.
- The three analyses accept **injected records**, so a partial verification is
  still valuable: export real uplink, device-status, and template data from a
  controller you cannot get write access to, feed it to
  `uplink_loss_and_latency_rca` / `network_health_score` /
  `config_template_drift`, and tick section 3 while leaving 4-6 open.
- Rate limits are the most likely live surprise. Run section 2 against a large
  org deliberately, and watch whether the budget guard or the controller's
  429 handling trips first.
- Record the result in the product line's verification ledger once green so the
  "verification debt" list stays accurate.

## UniFi platform — probed against a real standalone controller (2026-08-01)

A real **UniFi Network Application 10.4.57** (standalone, Docker + MongoDB) was
stood up to settle a standing code-review suspicion about this platform's auth.
What was established as fact:

1. **The tool's paths are correct.** `GET /api/self/sites` and
   `GET /api/s/default/stat/device` both return **200** on the real controller
   (verified with cookie auth). So the classic endpoint templates in
   `platforms/unifi.py` are real, not invented.
2. **`/proxy/network/integrations/v1/...` returns 404** on a standalone
   controller. That is the Integration API surface where UniFi introduced
   `X-API-KEY`; it is a UniFi OS console feature and does not exist here.
3. **An API key cannot be provisioned headlessly.** Key creation is UI-gated
   (Settings → Control Plane → Integrations); no REST shape for minting one
   could be found (`/api/self/apikey`, `/api/s/<site>/rest/apikey` → 400
   `api.err.InvalidObject`).
4. `x-api-key` appears in the controller's **frontend JS bundles** only, not in
   any plain-text server resource — suggestive, but NOT conclusive, since the
   Java server libraries are JARs.

**Bounded conclusion.** `fabric-aiops` authenticates UniFi with `X-API-KEY` only
and deliberately does not implement the cookie login. On a **standalone**
Network Application there is therefore no headless way to provision the only
credential it accepts, and the API surface that credential belongs to is absent.
Practically, the UniFi platform is **not usable against a standalone controller
without the UI**.

**Still formally unproven:** whether the classic `/api/...` endpoints would
accept a valid `X-API-KEY` if one were minted through the UI. That needs a real
UniFi OS console (UDM/Cloud Key) or a UI-generated key. Do not "fix" the auth on
the strength of this alone — verify first.

## Cisco ACI — built from real APIC responses (2026-09-21)

The ACI reads were written against **anonymized, real APIC responses** supplied
by a production user on [issue #1](https://github.com/AIops-tools/Fabric-AIops/issues/1)
(`tests/fixtures/aci/`, with the contributor's own `manifest.json` of what each
file omits), and their query mechanics against Cisco's own SDK
(`acitoolkit`). This is stronger than the other platforms' mock basis and
weaker than a complete live run: the fixtures are curated excerpts, and the
maintainers have not directly connected this tool to an APIC. The reporter did
run ACI read paths; see below.

### Provenance, per object and mechanism

| What | Basis |
|---|---|
| `fvCEp` + `fvRsCEpToPathEp` + `fvIp` + `fvReportingNode` + tag relations (nested, `rsp-subtree=full`, MAC filter) | **real response** |
| `fvAEPg` + `fvRsBd` / `fvRsProv` / `fvRsCons` (nested children) | **real response** (3 of 911 children kept) |
| `fvBD` + `fvRsCtx` + `fvSubnet`; `fvCtx` | **real response** |
| `vzBrCP` / `vzSubj` / `vzRsSubjFiltAtt` (flat subtree rows); `vzEntry` | **real response** (`vzFilter` itself not captured) |
| `faultInst` (active delegated pair; cleared/retaining incl. F3696) | **real response** |
| `aaaLogin` body + token/`refreshTimeoutSeconds`, `aaaRefresh`, re-login on 403, `page`/`page-size`, comma lists in `rsp-subtree-class` / `target-subtree-class` | **Cisco SDK** (`acitoolkit/acisession.py`, `acitoolkit.py`) |
| A vPC-learned `fvCEp` (`fabricPathDn` on one member leaf, formed relation on `protpaths-A-B`, both `fvReportingNode`s) — `09-endpoint-vpc.json`, APIC 5.3(2f) | **real response** (second batch, 2026-09-21) |
| IP lookup via `class/fvIp` + `eq(fvIp.addr,…)`; `fvRsConsIf` / `fvRsProtBy` / `vzInTerm` / `vzOutTerm` / `vzRsFiltAtt` shapes; `faultInst` under `topology/pod-P/node-N` subtrees | **documentation only** — not in the samples |

### Reporter's run against 0.12.0 (APIC 5.3(2f), switches n9000-15.3(2f))

Reported on issue #1 (2026-09-21), from the reporter's CLI runs — summaries,
not fixtures, except the vPC endpoint above:

- MAC and IP lookup of an endpoint on a single physical interface;
  EPG → BD → VRF including cross-tenant references into `common`; contract and
  filter expansion; `aci segment`; critical-fault listing with limit/truncation.
- A vPC endpoint: `kind: vpc`, `nodes: [301, 302]`, `attachmentFormed`,
  `segmentResolved` and `staticPathResolved` all true; tag relations in
  `missing-target` kept apart; fault scans of the EPG and both leaves with no
  failures, and the stated limit that vPC member interfaces are not matched.
- **One false positive, fixed in 0.12.1**: that vPC endpoint drew a medium
  "recorded path differs … may have moved" finding, because APIC records its
  `fabricPathDn` as `paths-301/…` while the formed relation is
  `protpaths-301-302/…` (same pathep). That is one attachment written per-leaf.
  The comparison now recognises a member-leaf path (`recordedPathMatch:
  "vpc-member"`), and a real disagreement no longer asserts a move. A vPC
  behind a FEX is **not** excused: no FEX sample exists, so it stays
  `differs` until one does.

Still not exercised live: a populated fault record from a vPC leaf, a complete
direct `fvIp` response, session refresh in a long-running MCP server, and
privilege errors. Inventory excerpts (`fabricNode`/`topSystem`, one leaf) and
one `l1PhysIf` page were received; the new inventory implementation below is
not yet validated against those full live paths.

### Live checklist (ACI)

- [ ] `doctor` logs in and reports the tenant count the APIC GUI shows.
- [x] `aci trace --mac` on a known endpoint: pod / leaf / interface match the
      GUI's endpoint tracker; EPG → BD → VRF match the tenant view.
- [x] Same endpoint by `--ip` returns the same endpoint (the IP path is
      documentation-built — this is its first real check).
- [x] A vPC-attached endpoint: `attachment.kind == "vpc"` with both leaf ids.
- [x] An EPG consuming a contract from `common`: the contract and its filter
      entries resolve across the tenant boundary.
- [ ] A session left idle past `refreshTimeoutSeconds`, then used again:
      one re-login, no error (from a long-running MCP server, not the CLI —
      the CLI logs in fresh every call and cannot exercise this).
- [ ] A read-only user denied a tenant: the error says privilege, not expiry.
- [ ] `aci faults` counts per severity match the GUI's fault summary.

**New inventory and physical-port reads** are implemented below; `topSystem`
enrichment and vPC/FEX physical-member resolution remain deferred.

## Governance hardening — local synthetic verification (2026-10-30)

The shared governance tests exercise a durable `pending` row before a write, refusal when the audit DB cannot persist that row, a visible pending row after finalization failure, explicit reconciliation to `unknown`, async/preview parity, result minimization, and metadata-only telemetry with `AIOPS_WORKFLOW_ID`. The tests use a temporary SQLite DB and synthetic tools; they do not claim a new live upstream write was performed. Existing audit rows and rotated archives from earlier releases are not automatically scrubbed. A pending intent from another process is never auto-reconciled. On POSIX the rotation/intent lock spans processes; on Windows it currently protects only threads in this process.

## ACI inventory and physical ports — 2026-12-02

Requested in [issue #1](https://github.com/AIops-tools/Fabric-AIops/issues/1#issuecomment-6954015189).
`aci_nodes_list`, `aci_interfaces_list` and `aci_interface_get` add fabricNode
inventory, l1PhysIf/ethpmPhysIf state and independent native counter reads.
Initial status on December 2: these additions were **not live-verified**;
see the December 10 update below for scoped reporter validation. Unlike the original trace chain,
their fixtures are synthetic; no new full APIC response batch has been received.

Official basis:
- [Cisco inventory procedure](https://developer.cisco.com/docs/apic-rest-api-configuration-guide/find-your-switch-inventory/): fabricNode.
- [Cisco REST query guide](https://www.cisco.com/c/en/us/td/docs/dcn/aci/apic/all/apic-rest-api-configuration-guide/cisco-apic-rest-api-configuration-guide/m_using_the_rest_api.html): subtree/class filtering, ordering and zero-based pages.
- [Cisco APIC fault guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/aci/apic/sw/all/faults/guide/b_APIC_Faults_Errors/b_IFC_Faults_Errors_chapter_01.html): physical-port MO and ethpmPhysIf.
- [Cisco ACI counter troubleshooting](https://www.cisco.com/c/en/us/support/docs/cloud-systems-management/application-centric-infrastructure-simulator/222919-troubleshoot-and-verify-the-fabric-with.html): rmonEtherStats, rmonDot3Stats, rmonEgrCounters, rmonIfOut.

Tests exercise constant-size paging/probes, invalid inputs, absent operational
state, admin-down versus link-down, malformed responses, independent failed
counter reads, exact 64-bit counter strings, and CLI/MCP entry points. A real
local HTTP stub exercises login cookies, encoded DNs, paging and native counters
through FabricConnection. This verifies client behavior, not APIC compatibility.

Still needed: full anonymized reads and GUI comparison on APIC for leaf/spine,
admin-disabled, enabled/no-link, link-up and breakout ports; negotiated speed;
zero and nonzero native error/drop counters with collection/reset context;
limited account visibility and multiple pages. Preserve DN mappings across
samples. A single counter sample cannot establish a rate or root cause.

## User validation and historical statistics — 2026-12-10

[Reporter evidence](https://github.com/AIops-tools/Fabric-AIops/issues/1#issuecomment-7554297307):
0.16.0 on APIC 6.1(6g), December 9 GUI comparisons. Leaf/spine filtering and
continuation passed: 72 leaf nodes and 5,336 physical-interface rows across
101 sequential pages, not an atomic snapshot. Admin-disabled, enabled with
sfp-missing, connected, error-disabled and breakout-child states/speeds matched
the GUI. A speed reported while down is not a negotiated speed.

All four RMON probes were empty on 15 samples: unavailable, not zero. GUI
Inspector reads returned eqptIngrErrPktsHist5min, eqptIngrTotalHist5min and
eqptEgrTotalHist5min from the respective HDeqpt*5min-0 RNs. One interval had
explicit zero error/discard values. Repeated Inspector reads covered the same
interval. The GUI used a different controller and identity; equivalent MCP
visibility is not established. This comment is the response-shape/endpoint
evidence; no complete raw fixtures were supplied.

The new client independently reads those exact direct DNs, preserving native
attributes and interval boundaries in historicalStatistics, separate from RMON.
Synthetic tests cover zeros, exact large integer strings, absent/denied reads,
wrong classes and wrong-port DNs. See the reporter follow-up below for scoped live verification. Nonzero
errors/drops, egress drops and statistics-clear time remain outstanding; resets are not interpreted as counter-clear timestamps.


## Reporter follow-up — historical statistics, 0.16.1

[Reporter account](https://github.com/AIops-tools/Fabric-AIops/issues/1#issuecomment-7604221523), APIC 6.1(6g): the account with `read-all` in all/common/mgmt could not see the requested statistics in GUI or REST. After adding read-only `admin` in `all`, fresh sessions retrieved all three historical sources on both controllers; restarting the persistent MCP service renewed its session. This is an observed access configuration, not a universal or minimum permission prescription.

MCP returned native string attributes and interval boundaries for connected, error-disabled and breakout-child ports. One connected interval explicitly reported zero errors/discards; the disabled port remained unavailable with `native=null`. All four RMON sources were available on the four tested ports. Nonzero errors/drops, egress-drop interpretation and statistics-clear timestamps remain unverified. This is reporter-supplied live evidence, not an independent run.

## December 16 acceptance of remaining scoped checks

[Reporter](https://github.com/AIops-tools/Fabric-AIops/issues/1#issuecomment-7747908644),
0.16.2: selected real samples preserved nonzero ingress cumulative/per-interval
values separately, native egress-drop fields separately from RMON, and an
explicit statistics-clear timestamp as native metadata. MCP fields matched API
samples. No timestamps were inferred or used as health verdicts. Reads were
separate observations, not an atomic snapshot or general hardware-compatibility
claim. No faults, counter clears, permission changes or service restarts were
induced. These complete the remaining agreed scoped checks for issue #1;
broader hardware and concurrency coverage is not implied.


## MCP outcome projection — 2026-12-27 (0.16.3)

The 0.16.2 published wheel was installed outside the checkout with MCP SDK
2.4.1. Real stdio ClientSession calls with synthetic ValueError/ReadTimeout
confirmed error/unknown audit rows but isError=false. This is an isolated local
protocol reproduction, not a new live APIC/Meraki test and does not invalidate
the previously accepted scope of issue #1.

The adapter executes the registered SDK callable once with raw conversion
disabled, lets governance finish on the original value, then uses SDK metadata
conversion and projects canonical errors/unknown into isError=true. Legacy
list/text errors use explicit internal carriers; ordinary business lists and
strings are not inferred to be failures from their contents. Audit now
recognizes those carriers and retains summary-only error/unknown metadata;
failed calls cannot produce an undo descriptor. Unknown list failures add
outcomeUnknown/note to the error item while preserving the outer list shape.
No authorization gate, policy toggle, audit bypass or automatic retry was added.

Tests in test_mcp_execution_outcomes.py cover direct raw values and actual
stdio clients, one durable pending intent before the synthetic effect, exactly
one execution, final audit status, absence of failed-call undo, successful
business error observations, null errors and unknown without an error field.
They fail against the pre-fix source. Existing live evidence remains scoped to
its original record; no production faults or writes were induced here.


Release checks for 0.16.3: 666 repository tests passed with the locked SDK;
Ruff and Bandit (zero Medium+) passed. All five root gates passed across 35
tools. The built wheel was installed into a new venv outside the checkout;
imports resolved to site-packages, MCP SDK 2.4.1, and all 24 new outcome tests
passed there. These checks add no live controller acceptance claim.


## CLI input and current documentation — 2026-12-29

The new `test_cli_secure_inputs.py` contract covers encrypted stdin storage,
hidden-prompt compatibility, legacy argv warnings on stderr, whitespace and
line-ending handling, bounded reads, and failure before password resolution
or storage for invalid inputs. These use synthetic credentials and isolated
stores; they add no live platform acceptance or production fault evidence.
The original credential path failed the new regressions before the correction.

Current installation examples and capability claims were reviewed separately
from historical verification records. Vendored governance source, platform
operations, authorization, risk levels, budgets and undo design are unchanged.
Full release validation and actual channel acceptance are recorded separately.

Release-candidate validation after the 0.16.4 bump: the locked full
suite passed (717 collected cases), Ruff passed, and Bandit reported zero
Medium-or-higher findings. A fresh outside-checkout installation of the built
wheel matched all Python source hashes and passed the MCP outcome tests.
All 35 tool suites and all five handbook gates passed for this batch.
