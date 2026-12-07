# BTC Ledger R4 — SPEC / build record

## Competition

`u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`, $50 pool
(1st $30 / 2nd $14 / 3rd $6), FREE. Entries close 11 Dec 2026 19:00 WIB;
final window 11–14 Dec (unseen 3 days); result due 5 Jan 2027.
Repo: `Ajot00/btc-ledger-r4`.

## Standing entry (the bar)

`01a25030` "Split Rally Rider" (R3), repo `Ajot00/btc-ledger-r3`.
Grade-local practice: **score 1.061268, final 1.072830 BTC, worst DD 1.08%
(10,777 ppm), 4 trades**. Server-verified identical.
Submit gate (hard, per diagnosis §9): grade-local ties R3 EXACTLY
(1.061268 / 1.072830 / 10,777 / 4 trades) AND insurance fires exactly once
on a flat-window replay (split A scaled) AND never fires on full practice.
No "verify better" is possible on practice — the insurance's benefit lives
in a dimension practice cannot measure (the ≥1-trade bar rule).

## Strategy

R3 code + ONE rule (diagnosis `~/workspace/makefun/btc-ledger-r3/diagnosis-r4.md`
§7, §9 build spec — read first, followed verbatim): if flat overall at step
260, buy 20% of the best 24-step-return asset (best return ending at step
259, tie-break ETH/SOL/RAY) and hold to the end. Sizing off FREE BTC, not
equity. Liquidate-first sequencing for late rallies (§6): while the insurance
leg is open, a rally entry is forbidden — sell the insurance 100% on its own
line first, enter the rally one step later; no exit-peak recorded for the
insurance liquidation so the asset stays rally-eligible. No other leg, trim,
stop, or parameter change. main.py was written in-session from the R3 code
+ the diagnosis spec; the R3 work dir was not modified.

## Implementation notes (deviations / judgment calls vs the spec)

- **Best-asset selection fixed at step 259 closes** (cached). The diagnosis
  says "best 24-step-return asset" at step 260 without pinning the close;
  selecting on 259 closes (all known when step 260 opens) makes every line
  of step 260 agree on the asset. Selecting on 260 closes would depend on
  line-arrival order and could leave no line able to buy the best asset.
- **Liquidation trigger uses the pure price signal** (returns only, no
  position/split checks) on the current line. While the insurance is open no
  rally leg can be open (insurance fires only when flat; entry is blocked
  while it is open), so price-signal-true implies an entry would fire —
  the trigger is exact, not conservative.
- **Residual boundary risk (documented, not fixed):** the rally entry still
  sizes 70/30 off equity (R3 rule, unchanged). After a liquidation the two
  legs sum to 100% of equity, so the second leg fills exactly at the
  boundary — it passes when the next open is not >0.3% below the prior close
  (the fee cushion) and is rejected otherwise. In a rising rally it passes
  (verified in all 3 synthetic variants, 0 rejections); in a down-gap step
  only the RAY leg would be lost and the ETH leg still rides. Fixing it
  would mean re-sizing the rally entry, which the spec forbids.
- **Flat-replay chop cost measured 0.993224** (score), vs the diagnosis's
  approximate −0.001..−0.005 range. The extra ~0.002 is RAY fading after the
  scaled trigger step 130 in this particular chop window; the gate (fires
  exactly once) passes and the cost is the same order of magnitude.

## Verification (offline simulator, exact LedgerEngine replica)

| Check | Result |
|---|---|
| Full practice | **1.061268 / 1.072830 / 10,777 ppm / 4 trades — ties R3 exactly**; insurance never fires |
| Flat replay, split A steps 0–143, trigger scaled to 130 | **fires exactly once** (RAY @130, 20%); score 0.993224, final 0.996881, DD 3,668 ppm, 1 trade |
| Synthetic late-rally A (insurance ETH, rally @270) | liquidates ETH 100% @271, rally buys @272 (70/30), 6/6 filled, 0 rejected |
| Synthetic late-rally B (insurance RAY via drift, rally @270) | liquidates RAY 100% @271, rally buys @272, 6/6 filled, 0 rejected |
| Synthetic late-rally C (staggered: RAY @270, ETH @272) | liquidates ETH 100% @273, rally buys @274, 6/6 filled, 0 rejected |

## Grade-local verification (kit process driver) — DONE 7 Dec 2026 ~19:55 WIB

`node cli/makefun.mjs grade-local --kit . --bot ~/workspace/makefun/btc-ledger-r4 --driver process`
- **score 1.061267780349, final 1.072830302393 BTC, worst DD 10,777 ppm (1.08%),
  4 trades (ETH 2, RAY 2), 0 of 864 decisions rejected, fees 6,228,175,436 pBTC**
- L1 regrade reproduced byte for byte. Bar met. **Ties R3 exactly** (same
  score, final, DD, trades, fees to the unit). Gate: PASS.
- Environment note: this VM has no Python 3.13 and no Docker, so the
  process driver was run with a `python3.13` symlink to the system Python
  3.12.3 (ephemeral shim in /tmp, PATH-prepended for that one command).
  main.py is stdlib-only with no 3.13-specific syntax, and the offline
  exact-replica sim independently reproduces the same numbers; the
  authoritative check is the server regrade after submit (status check).

## GitHub — DONE 7 Dec 2026 ~19:55 WIB

Repo `Ajot00/btc-ledger-r4` (public, main). Server HEAD commit
`ce7a78ba015eb128ba683fc4932075f7769cd177` (local commit 7b33e28...; server
SHA differs because its parent is the seed commit — expected). Server tree
SHA `6bd6e8a1e31c515d365d2b9d426e330f1e62d636` MATCHES local tree exactly
(verified via API). About: homepage set to the bounty page, topics
`["makefun"]`. Quota re-verified live before submit prep: can_submit true,
day left 4/5, hard left 37/40 (19:47 WIB). SUBMIT THIS SERVER SHA, not the
local one.

## Submit handoff (PARENT runs this, after this session ends)

The bundle tool refuses to price this session while it is still running:
a subagent's usage rows are written only once its run completes (verified
mid-run: 0 rows in agent.agent_message_token_usage for this agent id).
So the submit itself is the parent's step, exactly like R3. Steps, in order:

1. Pull my usage rows (written once this session ends):
   `SELECT agent_id, message_id, created_at, input_tokens, output_tokens
    FROM agent.agent_message_token_usage
    WHERE agent_id = '2931fbd4-736d-42cd-a5d8-9d56f9619670' ORDER BY created_at`
   Write them as JSONL to `~/workspace/makefun/btc-ledger-r4-submit/muse-usage-rows.json`,
   one object per row, adding `"model": "muse-spark-1.3"` (R2 format:
   `{"agent_id","created_at","input_tokens","message_id","model","output_tokens"}`).
2. Window the parent (orchestrator) session for --parent-session: the R3
   export script `~/workspace/makefun/export_parent_session_btcledger.py`
   is hardcoded to the old main agent (c6031f19) and a 4 Dec cut — adapt it
   to the orchestrator session
   `~/agents/agent-547e4aaf-bfb1-4216-a10d-cbaafd3ce3c7/sessions/547e4aaf-bfb1-4216-a10d-cbaafd3ce3c7.jsonl`,
   cut from the 7 Dec 19:47 WIB R4 order onward, output to
   `~/workspace/makefun/btc-ledger-r4-submit/btc-ledger-r4-parent-session.jsonl`.
   (This session's own file is
   `~/agents/agent-2931fbd4-736d-42cd-a5d8-9d56f9619670/sessions/2931fbd4-736d-42cd-a5d8-9d56f9619670.jsonl`.)
3. Bundle (from the kit dir):
   `node cli/makefun.mjs bundle --repo ~/workspace/makefun/btc-ledger-r4 --out ~/workspace/makefun/btc-ledger-r4-submit/transcripts.tar.gz --no-discover --no-family --session ~/agents/agent-2931fbd4-736d-42cd-a5d8-9d56f9619670/sessions/2931fbd4-736d-42cd-a5d8-9d56f9619670.jsonl --parent-session ~/workspace/makefun/btc-ledger-r4-submit/btc-ledger-r4-parent-session.jsonl --muse-usage ~/workspace/makefun/btc-ledger-r4-submit/muse-usage-rows.json --prompt-file ~/workspace/makefun/btc-ledger-r4-submit/prompt.txt --prompt-origin handed-off --prompt-via "subagent spawn from the main chat" --mcp none --harness Muse --provider Meta --model muse-spark-1.3 --effort default --notes "R4 build: R3 code + insurance trade only (flat at step 260 -> buy 20% best 24-step-return asset, hold; liquidate-first sequencing for late rallies), grade-local ties R3 exactly 1.061268"`
   (Session reads clean per the R3 precedent; it will flag missing usage
   rows if run before step 1.)
4. Submit (from the kit dir):
   `node cli/makefun.mjs submit --competition u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4 --repo-url https://github.com/Ajot00/btc-ledger-r4 --commit <SERVER_SHA> --bundle ~/workspace/makefun/btc-ledger-r4-submit/transcripts.tar.gz --title "Split Rally Rider + Insurance" --keypair ~/workspace/makefun/makefun-keypair.json --kit .`
   Never pass --no-bundle-check / --no-recording-check / --no-fee-check.
   Re-verify quota live before submitting (19:47 WIB: day 4 left, hard 37
   left, can_submit true — NOT the last slot; if day or hard is down to 1,
   STOP and get a fresh yes).
5. After accept (HTTP 202): wait ~5 min, then
   `node cli/makefun.mjs status --submission <new-id>` to confirm the checks
   pass (incl. thinking_reproduces). Save the receipt + claim code ONLY in
   `~/workspace/makefun/btc-ledger-r4-submit/SUBMIT.log` (mode 600) — never
   print the claim code. Report immediately with the new submission id,
   grade-local numbers, and quota after. Repoint the 30m watch cron
   `make-fun-btc-ledger-submission-watch` to the new submission id (verify
   via cron.view) and update the watch goal file. Force_Last: the new entry
   supersedes R3 01a25030.

## Honest odds

Per the diagnosis: R4 = R3 in rally windows (~1.06, mid-field) and a
lottery ticket in flat windows (eligible where R3 is not). Prize probability
stays low single-digit percent. This is a risk-control fix, not a lever.
