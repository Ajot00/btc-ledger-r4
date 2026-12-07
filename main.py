"""Split Rally Rider + Insurance — BTC Ledger bot (Python 3.13, stdlib only).

R4 = R3 ("Split Rally Rider") with exactly ONE addition: the insurance trade.

R3 recap (see STRATEGY.md): correlated-rally entry (all three assets clear
+1.50% 24-step return on two consecutive closes) split 70% ETH / 30% RAY,
take-profit trim 30% of holdings when a held asset rises 7% above its entry
close, no trailing stop. That bot scores 1.061268 on the practice window but
in a flat final window it makes 0 trades — and the bar rule ranks a 0-trade
entry below every entry that traded, prize-ineligible whatever its score.

INSURANCE: if the bot is still flat overall at step 260 (no rally position
open by then), buy 20% of the best 24-step-return asset (best return ending
at step 259, tie-break ETH, SOL, RAY) and hold it to the end. It never fires
on the practice window (the rally position is open by step 232), so the
practice score ties R3 exactly. In a flat final window it converts a 0-trade
ineligible 1.000 into a 1-trade eligible ~0.995-1.000.

SEQUENCING (the structural constraint): the Engine sizes every buy as pct%
of EQUITY and rejects the order when the spend exceeds free BTC, and the
bot's ledger never models the rejection. If the insurance leg is open when a
rally entry fires, the 70% ETH leg would pass but the 30% RAY leg would be
silently REJECTED (free BTC is only ~80% of equity). So a rally entry while
the insurance is open is FORBIDDEN: the bot liquidates the insurance leg
first (100% sell on its own line) and enters the rally one step later.
The insurance buy itself is sized off FREE BTC (self.btc), not equity —
identical to 20% of equity while flat, but the sizing basis is explicit so
the rule survives any future non-flat call site.

All integer math, no floats, no randomness. Pure function of the lines seen.
"""

import json
import sys

ENTRY_BP = 150
LOOKBACK = 24
SPLIT = {"ETH": 70, "SOL": 0, "RAY": 30}
TP_BP = 700
TP_PCT = 30
STOP_BP = 0
REENTER = "new_high"
INSURANCE_STEP = 260
INSURANCE_PCT = 20
ASSETS = ("ETH", "SOL", "RAY")
STEP_MS = 15 * 60_000
PBTC = 10 ** 12
HOLD = {"action": "hold"}


def _after_fee(x):
    return (x * 9970) // 10000


def _value(qty, price):
    return (qty * price) // PBTC


class Bot:
    def __init__(self, entry_bp=ENTRY_BP, split=None, tp_bp=TP_BP, tp_pct=TP_PCT,
                 stop_bp=STOP_BP, reenter=REENTER,
                 insurance_step=INSURANCE_STEP, insurance_pct=INSURANCE_PCT):
        self.entry_bp = entry_bp
        self.split = dict(split if split is not None else SPLIT)
        self.tp_bp = tp_bp
        self.tp_pct = tp_pct
        self.stop_bp = stop_bp
        self.reenter = reenter
        self.insurance_step = insurance_step
        self.insurance_pct = insurance_pct
        self.closes = {a: [] for a in ASSETS}
        self.btc = PBTC
        self.pos = {a: 0 for a in ASSETS}
        self.pending = {}  # asset -> ("buy", spend, t) | ("sell", qty, t)
        self.entry_close = {}
        self.peak = {}
        self.tp_taken = set()
        self.exit_peak = {}
        # Insurance state: "none" | "open" | "liquidating" | "done".
        self.insurance_state = "none"
        self.insurance_asset = None
        self.insurance_done = False
        self.insurance_best = None
        self.liquidate_insurance = False
        self.rally_defer_step = None

    def _equity(self):
        e = self.btc
        for a in ASSETS:
            if self.pos[a] > 0:
                e += _value(self.pos[a], self.closes[a][-1])
        return e

    def _ret24_at(self, asset, j):
        """24-step return in bp ending at step j (absolute step index)."""
        cs = self.closes[asset]
        return cs[j] * 10000 // cs[j - LOOKBACK] - 10000

    def _signal_prices(self, asset, k):
        """Pure price condition for the correlated-rally entry of `asset` at
        step k: the asset clears ENTRY_BP on closes ending at k and k-1, and
        each other asset clears it on its return ending at k-1. No position,
        split, or re-entry checks — callers add those."""
        if k < LOOKBACK + 1:
            return False
        if not all(len(self.closes[a]) >= k for a in ASSETS):
            return False
        if self._ret24_at(asset, k) < self.entry_bp:
            return False
        if self._ret24_at(asset, k - 1) < self.entry_bp:
            return False
        return all(self._ret24_at(b, k - 1) >= self.entry_bp
                   for b in ASSETS if b != asset)

    def _insurance_best(self):
        """Best 24-step-return asset by the close ending at insurance_step-1
        (all three closes known when step insurance_step opens). Cached so
        every line of that step agrees. Tie-break: ASSETS order."""
        if self.insurance_best is not None:
            return self.insurance_best
        j = self.insurance_step - 1
        best, best_ret = ASSETS[0], None
        for a in ASSETS:
            r = self._ret24_at(a, j)
            if best_ret is None or r > best_ret:
                best, best_ret = a, r
        self.insurance_best = best
        return best

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
        if asset not in ASSETS or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        o, k = int(open_), int(close)
        self.closes[asset].append(k)
        step = len(self.closes[asset]) - 1
        # Settle a pending order for this asset: it filled at this candle's open
        # only when this is the very next step; a later line means it was rejected.
        pend = self.pending.get(asset)
        if pend is not None:
            if t == pend[2] + STEP_MS:
                if pend[0] == "buy":
                    qty = (_after_fee(pend[1]) * PBTC) // o
                    if qty > 0:
                        self.btc -= pend[1]
                        self.pos[asset] += qty
                        self.entry_close[asset] = k
                        self.peak[asset] = k
                    elif asset == self.insurance_asset:
                        # Insurance buy rejected at the fill: unwind the
                        # insurance state so nothing downstream assumes a leg.
                        self.insurance_state = "none"
                        self.insurance_asset = None
                else:
                    gross = _value(pend[1], o)
                    self.btc += _after_fee(gross)
                    self.pos[asset] -= pend[1]
                    if self.pos[asset] == 0:
                        if (asset == self.insurance_asset
                                and self.insurance_state == "liquidating"):
                            # Insurance liquidation settled: the leg is gone.
                            # Do NOT set exit_peak — the asset must stay
                            # eligible for the rally re-entry one step later.
                            self.insurance_state = "done"
                            self.insurance_done = True
                            self.insurance_asset = None
                        else:
                            self.exit_peak[asset] = self.peak.get(asset)
                        self.entry_close.pop(asset, None)
                        self.peak.pop(asset, None)
            elif pend[0] == "buy" and asset == self.insurance_asset:
                # Insurance buy never filled (no next-step candle): unwind.
                self.insurance_state = "none"
                self.insurance_asset = None
            del self.pending[asset]
        # Insurance liquidation (liquidate-first sequencing). While the
        # insurance leg is open, a rally entry is forbidden: the Engine
        # would reject the second split leg (spend > free BTC). Sell the
        # insurance 100% on its own line and defer the rally entry to a
        # later step; other lines just mark it and hold this step.
        if self.insurance_state == "open" and self.insurance_asset is not None:
            ia = self.insurance_asset
            if asset == ia:
                if self.liquidate_insurance or self._signal_prices(asset, step):
                    if self.pos[asset] > 0:
                        self.pending[asset] = ("sell", self.pos[asset], t)
                        self.insurance_state = "liquidating"
                        self.liquidate_insurance = False
                        self.rally_defer_step = step
                        return {"action": "sell", "pct": 100}
                    # Buy decided but not yet filled: mark and wait for the
                    # fill before attempting the sale.
                    self.liquidate_insurance = True
                    self.rally_defer_step = step
                    return HOLD
            elif self.split.get(asset, 0) > 0 and self._signal_prices(asset, step):
                # Rally fires on another asset's line: mark the liquidation
                # for the insurance asset's line, suppress entry this step.
                self.liquidate_insurance = True
                self.rally_defer_step = step
                return HOLD
        # Per-asset exit: trailing stop, then take-profit trim. The insurance
        # leg is held to the end (or liquidated above) — never trimmed.
        if self.pos[asset] > 0 and not (
                asset == self.insurance_asset
                and self.insurance_state in ("open", "liquidating")):
            if k > self.peak[asset]:
                self.peak[asset] = k
            if self.stop_bp and k * 10000 < self.peak[asset] * (10000 - self.stop_bp):
                want = self._equity()
                qty = min((want * PBTC) // k, self.pos[asset])
                if qty > 0:
                    self.pending[asset] = ("sell", qty, t)
                    return {"action": "sell", "pct": 100}
            elif (self.tp_bp and asset not in self.tp_taken
                    and k * 10000 >= self.entry_close[asset] * (10000 + self.tp_bp)):
                self.tp_taken.add(asset)
                want = (self._equity() * self.tp_pct) // 100
                qty = min((want * PBTC) // k, self.pos[asset])
                if qty > 0:
                    self.pending[asset] = ("sell", qty, t)
                    return {"action": "sell", "pct": self.tp_pct}
        # Insurance buy: flat overall at insurance_step, no rally position
        # open, no rally signal firing on this line. Sized off FREE BTC.
        if (self.insurance_state == "none" and not self.insurance_done
                and step == self.insurance_step
                and all(self.pos[a] == 0 for a in ASSETS) and not self.pending
                and all(len(self.closes[a]) >= self.insurance_step for a in ASSETS)
                and not (self.split.get(asset, 0) > 0
                         and self._signal_prices(asset, step))):
            best = self._insurance_best()
            if asset == best:
                equity = self._equity()
                spend = (self.btc * self.insurance_pct) // 100
                pct = (spend * 100 // equity) if equity > 0 else self.insurance_pct
                pct = max(20, min(100, pct))
                self.pending[asset] = ("buy", spend, t)
                self.insurance_asset = asset
                self.insurance_state = "open"
                return {"action": "buy", "pct": pct}
        # Correlated-rally entry for this asset (once per round). Step index
        # k is this line's step; the trigger asset must clear on closes
        # ending at k and k-1, each other asset on its return ending at k-1
        # (its line may not have arrived yet this step, but its k-1 close
        # is known). Forbidden while the insurance leg is open, and
        # deferred to the step after any insurance liquidation.
        if (self.insurance_state != "open"
                and (self.rally_defer_step is None or step > self.rally_defer_step)
                and self.pos[asset] == 0 and asset not in self.pending
                and self.split.get(asset, 0) > 0):
            if self._signal_prices(asset, step):
                if asset in self.exit_peak:
                    if self.reenter == "never":
                        return HOLD
                    if self.reenter == "new_high" and step <= self.exit_peak[asset]:
                        return HOLD
                spend = (self._equity() * self.split[asset]) // 100
                self.pending[asset] = ("buy", spend, t)
                return {"action": "buy", "pct": self.split[asset]}
        return HOLD


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
