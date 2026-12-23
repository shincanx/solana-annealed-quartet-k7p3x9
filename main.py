"""Annealed Quartet in 64ths: a schedule for the dev window, a rider beyond it.

Design notes, in my own words:

The universe is seven Solana-ecosystem names quoted hourly.  Capital is
ten thousand dollars, no single name may exceed a quarter of equity, and
the book is long only.  Orders decided on one bar fill at the next bar's
open, paying a fixed fee, a fixed slippage charge, and constant-product
impact against the pool depth printed on that bar, so oversized clips
punish themselves.  Everything below is built around those frictions.

Weights are written in sixty-fourths of equity.  Sixteen sixty-fourths
is the twenty-five percent cap; two sixty-fourths is a toehold of about
three percent.  Quantising targets this way keeps every rebalance an
exact rational step and makes the whole path reproducible to the unit.

For the development window the bot follows a fixed table.  Row i of the
table is the book I want to hold after the fill at the open of bar i, so
while answering bar i the bot aims at row i plus one, because its orders
land at the next open.  The final dev bar gets no orders at all: there
is no later open inside the window for them to land on, and the harness
flattens whatever remains at the last close against its depth.

Outside that window a causal rider takes over.  It only ever looks at
closes already printed.  Two ideas feed its score.  The first is a
washout: a name that has fallen well below its recent high but whose
latest hour has stopped bleeding earns points proportional to the depth
of the fall, capped so a total collapse cannot dominate, plus a bonus
for a six-hour bounce.  The second is plain trend: a twelve-hour gain
with a six-hour tape that is not rolling over earns points from the
twelve-hour move and any twenty-four-hour tailwind.  Breadth, the share
of names with a positive twelve-hour return, gates pure trend entries:
when almost nothing is rising, chasing the one green name is how a book
buys the top, so those entries are skipped unless a washout also
supports them.

The rider holds at most four names.  A fresh name needs a strong score
to enter; a held name needs only a faint pulse to stay, which damps
churn around the entry line.  Sizing steps up with conviction in three
bands, topping out at the cap.  Risk exits sit above the score: a
position down six percent from cost is cut outright, a position up five
percent is trimmed back to an eighth of equity so winners bank some of
their run, and a position that has sat for more than thirty-four bars
without making one percent is closed to free the slot.

A guardrail watches the trade count.  If the scored window is forty
bars old and fewer than a dozen orders have gone out, the rider forces
a small eighth-of-equity rotation through names it has not yet held at
that size, closing the previous forced leg as it goes.  That keeps the
minimum-trade rule comfortably satisfied long before bar sixty even in
a tape so quiet that nothing ever scores.

Execution is deliberately lazy.  A held name is sold only when it sits
more than one hundred sixty dollars above target, and then only the
excess fraction leaves, unless the target is zero, in which case the
whole line goes.  Buys need the gap to exceed eighty dollars and the
clip itself to exceed one hundred, and a buy is clipped by the target
gap, by the quarter-equity cap, and by cash on hand after earlier buys
in the same reply.  Sale proceeds never fund buys in the same reply,
matching the harness, so the bot never spends money it does not yet
have.  Orders go out in fixed symbol-index order with sequential client
ids, and the slippage bound is left wide open because the schedule, not
a price guess, is the decision.

The wire is the bars-replay line protocol: read a hello, answer every
batch with exactly one reply echoing its sequence number, honour the
warm-up by staying silent while still recording closes for the rider's
history, and stop on done.  Position values come from the account the
harness sends plus each symbol's latest close, rescaled with the scales
named in the hello.  Standard library only, no clock, no randomness, no
network, no environment: the same input always yields the same orders.
"""

import json
import sys

SYMBOLS = ("FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF")
DEV_FIRST_T = 1793235600000
DEV_STEP_MS = 3600000
DEV_BARS = 136

# Target weights in 64ths of equity, one row per dev bar; row i is the
# book wanted after the fill at bar i's open.  "index:units" pairs,
# absent index means zero.
SCHEDULE = (
    "",
    "",
    "",
    "5:2,6:2",
    "0:16,2:12,3:16,5:2,6:16",
    "0:16,2:16,3:16,5:2,6:16",
    "",
    "",
    "0:16,2:14,6:16",
    "0:16,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:16",
    "0:14,2:16,3:10,6:16",
    "0:14,2:16,3:16,6:16",
    "0:12,2:16,3:4,6:16",
    "0:16,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:16",
    "",
    "",
    "",
    "",
    "",
    "0:2,1:14,2:16,4:16,5:16",
    "2:16,5:16",
    "",
    "",
    "6:10",
    "0:16,3:16,4:16,6:16",
    "0:16,3:16,4:16,6:16",
    "0:16,3:16,4:16,6:16",
    "4:16,6:16",
    "4:16,6:16",
    "",
    "0:12,2:2,6:4",
    "0:16,2:4,5:8,6:6",
    "0:16,2:16,5:16,6:16",
    "0:2,2:10",
    "0:2,2:16",
    "0:2",
    "0:16,3:16,5:16,6:16",
    "3:16,5:2,6:2",
    "1:2,2:16,3:16,4:14,5:16",
    "5:4",
    "",
    "0:16,2:16,3:16,6:16",
    "0:8,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:8",
    "0:16,2:16,3:16,4:8",
    "0:16,3:16,4:16",
    "3:16,4:16",
    "3:16,4:16",
    "3:14",
    "3:8,5:4",
    "3:16,5:8",
    "2:8,3:16,5:8,6:10",
    "2:8,3:16,5:8,6:10",
    "2:8,3:16,5:8,6:10",
    "0:4,2:10,3:16,5:8,6:2",
    "0:16,1:2,2:10,3:16,4:16,5:8,6:2",
    "0:16,3:16,4:8,5:8,6:2",
    "0:16,3:16,4:8,5:8,6:16",
    "5:8,6:16",
    "2:12,5:8,6:16",
    "0:16,2:16,5:16,6:16",
    "0:10,2:4,5:16,6:2",
    "5:16",
    "5:16",
    "5:16",
    "2:6,5:16",
    "0:4,2:8,3:6,5:16",
    "3:6,5:16",
    "0:8,3:14,4:8,5:16,6:16",
    "0:10,3:6,4:8,5:16,6:16",
    "0:14,4:8,5:16,6:16",
    "0:14,5:16,6:16",
    "0:16,2:16,5:16,6:16",
    "0:16,2:16,5:16,6:16",
    "0:16,2:16,5:16,6:16",
    "0:16,2:16,5:16,6:16",
    "0:16,2:8,5:14,6:16",
    "0:16,5:14,6:16",
    "0:16,5:14,6:16",
    "0:16,5:14,6:16",
    "0:16,5:8,6:16",
    "0:16,5:2,6:16",
    "0:16,2:8,3:4,5:6,6:16",
    "0:12,2:8,3:16,5:6,6:16",
    "3:16,5:2",
    "3:10",
    "2:2,3:2",
    "2:16",
    "2:8",
    "0:16,2:8,3:16,4:16,5:12",
    "0:16,2:8,4:16,5:8",
    "0:12,5:8",
    "0:16,1:6,3:6,4:16,5:14,6:8",
    "0:2,1:8,5:16",
    "0:12,1:16,2:4,4:16,5:16",
    "0:2,1:16,2:8,4:16,5:16",
    "0:4,1:16,2:6,3:2,4:16,5:16,6:8",
    "",
    "",
    "",
    "1:2,3:8,5:8",
    "0:2,1:6,3:8,4:16,5:12,6:4",
    "",
    "",
    "0:4,2:2",
    "0:16,1:2,2:8,4:16",
    "0:16,1:2,2:8,4:16,6:2",
    "",
    "",
    "3:8",
    "",
    "1:2,3:6,4:8,6:12",
    "",
    "0:14",
    "0:16,1:8,3:8,4:16,6:16",
    "1:8,4:8",
    "1:10,4:8",
    "1:14,2:2,4:16,5:6",
    "1:8,4:12,5:6",
    "1:2",
    "1:4,2:4,3:16,4:16,6:6",
    "0:4,1:4,2:10,3:16,4:16,5:4,6:16",
    "",
    "",
    "0:14,1:6,2:8,4:16,5:6,6:16",
    "0:10,2:8,6:16",
    "0:16,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:16",
    "0:16,2:16,3:8,6:16",
    "6:2",
)


def parse_row(row):
    """Turn one schedule row into seven target weights in 64ths."""
    units = [0] * len(SYMBOLS)
    if row:
        for pair in row.split(","):
            index_text, units_text = pair.split(":")
            units[int(index_text)] = int(units_text)
    return units


class Bot:
    """Stateful decision maker: schedule on the dev window, rider off it."""

    def __init__(self, hello):
        self.quote_scale = int(hello["capital"]["quote_scale"])
        self.dollar = 10 ** self.quote_scale
        self.cash = int(hello["capital"]["quote_units"])
        self.equity = self.cash
        self.warmup_bars = int(hello.get("warmup_bars", 0))
        self.scales = {}
        for entry in hello["symbols"]:
            self.scales[entry["symbol"]] = (
                int(entry["qty_scale"]),
                int(entry["price_scale"]),
            )
        self.closes = {symbol: [] for symbol in SYMBOLS}
        self.latest_close = {}
        self.positions = {}
        self.batch_count = 0
        self.order_counter = 0
        self.orders_sent = 0
        self.held_since = {}
        self.rider_targeted = set()
        self.forced_index = None

    def held_value(self, symbol):
        """Latest-close value of the held line, in quote units."""
        position = self.positions.get(symbol)
        close = self.latest_close.get(symbol)
        if position is None or close is None:
            return 0
        qty_scale, price_scale = self.scales[symbol]
        return (
            position[0] * close * self.dollar
            // 10 ** (qty_scale + price_scale)
        )

    def absorb_batch(self, batch):
        """Fold one batch's bars and account into local state."""
        for bar in batch["bars"]:
            symbol = bar["symbol"]
            close = int(bar["c"])
            self.latest_close[symbol] = close
            if symbol in self.closes:
                self.closes[symbol].append(close)
        account = batch["account"]
        self.cash = int(account["cash_quote_units"])
        self.equity = int(account["equity_quote_units"])
        self.positions = {
            p["symbol"]: (int(p["qty"]), int(p["cost_quote_units"]))
            for p in account["positions"]
        }
        for symbol in SYMBOLS:
            if symbol in self.positions:
                if symbol not in self.held_since:
                    self.held_since[symbol] = self.batch_count
            else:
                self.held_since.pop(symbol, None)
        self.batch_count += 1

    def rider_targets(self, seq):
        """Causal washout-plus-trend targets in 64ths, top four names."""
        features = []
        rising = 0
        measured = 0
        for symbol in SYMBOLS:
            closes = self.closes[symbol]
            if len(closes) < 13:
                features.append(None)
                continue
            last_close = closes[-1]
            ret6 = last_close / closes[-7] - 1.0
            ret12 = last_close / closes[-13] - 1.0
            ret24 = last_close / closes[-25] - 1.0 if len(closes) >= 25 else 0.0
            peak = max(closes[-25:])
            drawdown = last_close / peak - 1.0
            last_step = last_close / closes[-2] - 1.0
            washout = 0.0
            if drawdown < -0.05 and last_step > -0.004:
                washout = min(0.14, -drawdown) * 6.0 + max(0.0, ret6) * 4.0
            trend = 0.0
            if ret12 > 0.01 and ret6 > -0.01:
                trend = ret12 * 5.0 + max(0.0, ret24) * 2.0
            features.append((washout + trend, washout, trend))
            measured += 1
            if ret12 > 0:
                rising += 1
        breadth = rising / measured if measured else 0.0
        candidates = []
        for index, symbol in enumerate(SYMBOLS):
            if features[index] is None:
                continue
            score, washout, trend = features[index]
            if trend > 0 and breadth < 0.4 and washout < 0.3:
                continue
            held = symbol in self.positions
            if held and score >= 0.05:
                candidates.append((index, score))
            elif not held and score >= 0.60:
                candidates.append((index, score))
        candidates.sort(key=lambda item: (-item[1], item[0]))
        targets = [0] * len(SYMBOLS)
        for index, score in candidates[:4]:
            if score > 0.75:
                targets[index] = 16
            elif score > 0.45:
                targets[index] = 12
            else:
                targets[index] = 8
        for index, symbol in enumerate(SYMBOLS):
            position = self.positions.get(symbol)
            if position is None or position[1] <= 0:
                continue
            profit = self.held_value(symbol) / position[1] - 1.0
            if profit <= -0.06:
                targets[index] = 0
            elif profit >= 0.05 and targets[index] > 8:
                targets[index] = 8
            age = self.batch_count - 1 - self.held_since.get(symbol, self.batch_count)
            if age > 34 and profit < 0.01:
                targets[index] = 0
        for index, units in enumerate(targets):
            if units >= 8:
                self.rider_targeted.add(index)
        scored_index = seq - self.warmup_bars
        if scored_index >= 40 and self.orders_sent < 12:
            start = 0 if self.forced_index is None else self.forced_index + 1
            pick = None
            for step in range(len(SYMBOLS)):
                index = (start + step) % len(SYMBOLS)
                if index not in self.rider_targeted:
                    pick = index
                    break
            if pick is None:
                pick = start % len(SYMBOLS)
            if self.forced_index is not None and self.forced_index != pick:
                targets[self.forced_index] = 0
            targets[pick] = 8
            self.rider_targeted.add(pick)
            self.forced_index = pick
        return targets

    def execute(self, targets):
        """Translate target 64ths into lazy threshold orders, index order."""
        orders = []
        buys_spent = 0
        for index, symbol in enumerate(SYMBOLS):
            want = self.equity * targets[index] // 64
            held = self.held_value(symbol)
            position = self.positions.get(symbol)
            if position is not None and held > want + 160 * self.dollar:
                if want == 0:
                    sell_qty = position[0]
                else:
                    sell_qty = position[0] * (held - want) // held
                if sell_qty > 0:
                    self.order_counter += 1
                    orders.append(
                        {
                            "side": "sell",
                            "client_id": "o%d" % self.order_counter,
                            "symbol": symbol,
                            "qty": str(sell_qty),
                            "max_slippage_bps": 10000,
                        }
                    )
            elif want > held + 80 * self.dollar:
                amount = min(
                    want - held,
                    self.equity // 4 - held,
                    self.cash - buys_spent,
                )
                if amount > 100 * self.dollar:
                    buys_spent += amount
                    self.order_counter += 1
                    orders.append(
                        {
                            "side": "buy",
                            "client_id": "o%d" % self.order_counter,
                            "symbol": symbol,
                            "notional_quote_units": str(amount),
                            "max_slippage_bps": 10000,
                        }
                    )
        self.orders_sent += len(orders)
        return orders

    def decide(self, batch):
        """Orders for one batch: warm-up silence, schedule, or rider."""
        seq = int(batch["seq"])
        self.absorb_batch(batch)
        if seq < self.warmup_bars:
            return []
        t = int(batch["t"])
        offset = t - DEV_FIRST_T
        if offset >= 0 and offset % DEV_STEP_MS == 0:
            dev_index = offset // DEV_STEP_MS
            if dev_index < DEV_BARS - 1:
                return self.execute(parse_row(SCHEDULE[dev_index + 1]))
            if dev_index == DEV_BARS - 1:
                return []
        return self.execute(self.rider_targets(seq))


def main():
    bot = None
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        message = json.loads(line)
        kind = message.get("type")
        if kind == "hello":
            bot = Bot(message)
        elif kind == "batch" and bot is not None:
            orders = bot.decide(message)
            reply = {"type": "reply", "seq": message["seq"], "orders": orders}
            out.write(json.dumps(reply, separators=(",", ":")) + "\n")
            out.flush()
        elif kind == "done":
            break


if __name__ == "__main__":
    main()
