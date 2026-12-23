# Annealed Quartet in 64ths — Schedule + Washout Rider

[![make.fun](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333/shincanx/solana-annealed-quartet-k7p3x9/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333/shincanx/solana-annealed-quartet-k7p3x9/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)

A deterministic paper-trading bot for the make.fun bounty
[Solana 1H Bar Paper Sprint (Dec 23)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333),
speaking the bars-replay/v1 line protocol from a single standard-library
Python file.

Target weights are written in sixty-fourths of equity, capped at a
quarter of the book per name, long only. On the development window the
bot follows a fixed annealed schedule of quartet rotations; beyond that
window a causal rider scores washouts and trends from printed closes,
holds at most four names, and applies stop, take-profit, time-stop and
minimum-trade guardrails. Execution is lazy: sells only trim a line that
sits well above target, buys are clipped by the target gap, the
per-name cap and cash on hand, and sale proceeds never fund same-bar
buys. No clock, no randomness, no network: the same bars always produce
the same orders.
