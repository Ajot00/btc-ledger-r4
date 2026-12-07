# Split Rally Rider + Insurance — STRATEGY.md

## The idea in one paragraph

R3 ("Split Rally Rider") sits in BTC through the chop, enters a correlated
rally split 70% ETH / 30% RAY once all three assets confirm a +1.50% 6-hour
return on two consecutive closes, then banks 30% of holdings when a held
asset rises 7% above its entry close. It scores 1.061268 on practice. R4
adds exactly one rule, the **insurance trade**: if the bot is still flat
overall at step 260 (no rally position open by then), it buys 20% of the
best 24-step-return asset and holds it to the end. The insurance never fires
on the practice window (the rally position is open by step 232), so R4 ties
R3 exactly on practice. Its purpose is the bar rule: an entry needs ≥1
filled trade of its own, and a 0-trade entry ranks below every entry that
traded and takes no prize, even with a high score. In a flat final window
R3 scores ~1.000 with 0 trades (ineligible); R4 scores ~0.995–1.000 with 1
trade (eligible). This is a risk-control fix, not a score lever: it adds no
score and does not close the gap to the practice top 3 (non-causal oracle
replays). See `diagnosis-r4.md` in the R3 work dir for the full diagnosis.

## Rules (all integer math, no floats, no randomness)

**State.** Same ledger as R3: BTC balance, positions, pending orders (fill at
the next candle's open, 0.3% fee), total holdings `E`. Prices are Python ints
in pico-BTC; percentages are integer basis points.

**Entry — correlated rally, confirmed twice.** Identical to R3: on an
asset's line, that asset's 24-step return clears +1.50% on the close ending
at k AND on the close ending at k−1, and each other asset's 24-step return
ending at k−1 also clears +1.50%. Buy SPLIT[asset]% of total holdings:
**ETH 70%, RAY 30%** (SOL 0% — weakest rally return, worst pullback). Each
asset bought at most once per entry round.

**Take-profit trim.** Identical to R3: once a held asset's close rises 7%
above its entry close, sell 30% of total holdings in that asset, once per
asset per round. The insurance leg is never trimmed — it is held to the end
(or liquidated, below).

**No trailing stop, no re-entry chasing.** As R3.

**Insurance.** At step 260, if the bot is flat overall (no position, no
pending order) and no rally signal is firing on the current line, buy the
best 24-step-return asset (best return ending at step 259, tie-break ETH,
SOL, RAY) with 20% of FREE BTC (`self.btc`, not equity — identical while
flat, but the sizing basis is explicit). Hold to the end. Fires at most
once. The selection is fixed from step-259 closes so every line of step 260
agrees on which asset is best.

**Liquidate-first sequencing.** The Engine sizes every buy as pct% of
EQUITY and rejects the order when the spend exceeds free BTC, and the bot's
ledger never models the rejection. With the insurance leg open (free BTC
~80% of equity), a rally entry's 70% ETH leg would pass but its 30% RAY
leg would be silently REJECTED. So while the insurance leg is open, a rally
entry is forbidden: when the rally signal fires, the bot sells the insurance
leg 100% on its own line first and enters the rally one step later. If the
signal fires on another asset's line first, that line marks the liquidation
and holds; the sale executes on the insurance asset's line (same step if it
has not passed yet, next step otherwise) and entry follows one step after
the sale. The liquidated asset keeps its rally eligibility (no exit-peak is
recorded for an insurance liquidation).

## Why this should work on an unseen window (not just on practice)

1. The insurance changes nothing in rally windows (never fires) and nothing
   on practice (verified: byte-identical trace). Its only effect is in flat
   windows, where it converts an ineligible 0-trade entry into an eligible
   1-trade entry at a measured chop cost of ~−0.007 score on the practice
   chop split (0.993224 vs 1.000000, 1 trade).
2. The rally entry, split, and trim are unchanged from R3, with the same
   regime-detection (not schedule-fitting) justification: see R3 STRATEGY.md.
3. The downside is bounded: the most the insurance can lose in a flat
   window is 20% of holdings times that asset's drift to the end of the
   window plus one 0.3% fee; in a late-rally window the leg is liquidated
   before the rally entry, so at most a few steps of drift are at stake.

## Practice-window numbers (grade-local, kit process driver)

| Version | Score | Final BTC | Worst DD | Trades |
|---|---|---|---|---|
| **R4 (this bot)** | **1.061268** | **1.072830** | **1.08%** | **4** |
| R3 (standing entry 01a25030) | 1.061268 | 1.072830 | 1.08% | 4 |

Walk-forward: first half (chop only, trigger scaled to step 130) — score
0.993224, 1 trade (insurance fires exactly once, RAY). Second half (rally)
— same as the full window. Synthetic late-rally windows (flat then a sharp
rally after step 260): insurance fires at 260, liquidates 100% on the rally
signal, both rally legs fill one step later, 0 rejected orders (3 variants:
insurance ETH / insurance RAY / staggered rally).

## Parameters

`ENTRY_BP = 150` (1.50% 24-step return, confirmed twice, all three assets),
`LOOKBACK = 24`, `SPLIT = {ETH: 70, SOL: 0, RAY: 30}`, `TP_BP = 700`,
`TP_PCT = 30`, `STOP_BP = 0`, `REENTER = "new_high"`,
`INSURANCE_STEP = 260`, `INSURANCE_PCT = 20`.
