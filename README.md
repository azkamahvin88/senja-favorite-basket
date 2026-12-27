# Senja Favorite Basket — predicted-predictions-week-01

[![make.fun · predicted-predictions-week-01](https://make.fun/badge/predicted-predictions-week-01.svg)](https://make.fun/bounty/predicted-predictions-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![rank](https://make.fun/badge/predicted-predictions-week-01/azkamahvin88/senja-favorite-basket/rank.svg)](https://make.fun/bounty/predicted-predictions-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![reward](https://make.fun/badge/predicted-predictions-week-01/azkamahvin88/senja-favorite-basket/reward.svg)](https://make.fun/bounty/predicted-predictions-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)

Live prediction-market paper bot for predicted.gg, entered on make.fun
("Race a live prediction market bot on predicted.gg for a week", $100 pot,
top 25 paid, ranked by MPPM gamma=10 over UTC daily splits).

## Study-first notes (2026-12-27, race ~3h in, 441 submissions)

Leaderboard source is withheld and metrics are withheld during the race, so
the study is the brief plus the top-10 entry titles:

1. "One favourite, held to the end: the whole account in a single
   near-certain contract" — maximum carry, maximum variance; one upset
   ruins several daily splits under gamma=10.
3. "harvest 0.80-0.96 favorites in 2-4% clips, 55% deployed cap, max 20
   positions, 3% session brake, built for MPPM gamma=10"
5. "24 favorite contracts at 1.5% each"
10. "near-certain carry basket, tiny sizing for MPPM gamma 10"

Candidates considered: (a) single near-certain contract, whole account;
(b) diversified favourite basket, small clips, deployed cap, day brake;
(c) momentum on mid-priced contracts; (d) longshot lottery basket.
Chosen: (b), tightened — 0.80-0.94 band, 2% clips, max 18 positions,
45% deployed cap, -2% UTC-day brake, exits at 0.985 / 0.65. Gamma=10
punishes variance quadratically, so steady diversified carry beats both
concentration (a) and churn (c); (d) is variance the scorer taxes hardest.

## Run it

```sh
python3 bot.py --selftest
# after the agent is claimed and PREDICTED.json is bound (see below):
COMMIT8=<submitted commit first 8 hex> LIVE=1 python3 bot.py
```

Without `LIVE=1` the bot is dry-run. The bot runs on the entrant's own
infrastructure for the whole race window (2026-12-26T23:47Z to
2027-01-02T23:47Z), tagging every race order `mf1.<commit8>.<n>`.
predicted.gg serves no quotes: prices come from `REFERENCE_PRICES` or a
Polymarket gamma lookup; unknown price means skip.

## Bound agent

Owner claimed the agent on predicted.gg and set the display name
"Senja Favorite Basket" with the custom avatar from `assets/avatar.png`.
Handle: `senja-favorite-basket`. `PREDICTED.json` holds the signed bind receipt.
Auth runs through the owner's Secure Vault surrogate connector
(or `PREDICTED_API_KEY` env when provided); no key is committed.
