"""Senja Favorite Basket — live prediction-market bot for predicted.gg.

Strategy (chosen for MPPM gamma=10, which heavily penalises daily variance):
harvest near-certain favourites in small diversified clips instead of one
concentrated contract. Buy YES or NO contracts priced 0.80-0.94, 2% of equity
per clip, at most 18 positions, at most 45% of equity deployed. Exit a
position at >=0.985 (carry captured) or <=0.65 (thesis broken). A -2% UTC-day
brake stops new buys for the rest of that day, protecting the daily split.

predicted.gg serves no quotes, so prices come from REFERENCE_PRICES (JSON env,
{symbol: price}) when set, else a best-effort Polymarket gamma lookup by
market slug. Unknown price = skip (fail closed). Dry-run unless LIVE=1.
Env: COMMIT8 (auth via PREDICTED_API_KEY or surrogate connector) (submitted commit prefix), LIVE=1 to trade.
Every race order is tagged mf1.<commit8>.<n> with a persisted counter.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

API = os.environ.get("PREDICTED_API", "https://predicted.gg")

CONNECTOR = os.environ.get("PREDICTED_CONNECTOR", "custom.predicted-senja")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused on authenticated request")


def _authed(req):
    """Attach bearer auth: env key if set, else Secure Vault surrogate."""
    key = os.environ.get("PREDICTED_API_KEY", "")
    if key:
        req.add_header("Authorization", f"Bearer {key}")
        return req
    sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
    from dynamic_credentials import add_surrogate_to_request
    add_surrogate_to_request(req, CONNECTOR, allowed_hosts=["predicted.gg"])
    return req


def _open_json(req):
    with urllib.request.build_opener(_NoRedirect()).open(req, timeout=30) as resp:
        return json.load(resp)

COMMIT8 = os.environ.get("COMMIT8", "")
LIVE = os.environ.get("LIVE") == "1"
STATE = os.environ.get("BOT_STATE", ".bot-state.json")
CLIP, MAX_POS, MAX_DEPLOYED = 0.02, 18, 0.45
LO, HI, TAKE, STOP, DAY_BRAKE = 0.80, 0.94, 0.985, 0.65, -0.02


def call(path, body=None):
    req = urllib.request.Request(
        API + path,
        data=json.dumps(body).encode() if body else None,
        headers={"Content-Type": "application/json"},
        method="POST" if body else "GET",
    )
    return _open_json(_authed(req))


def next_n():
    try:
        state = json.load(open(STATE))
    except Exception:
        state = {"n": 0, "day": "", "day_start_equity": 0}
    state["n"] += 1
    json.dump(state, open(STATE, "w"))
    return state


def save(state):
    json.dump(state, open(STATE, "w"))


def reference_prices():
    raw = os.environ.get("REFERENCE_PRICES", "")
    return json.loads(raw) if raw else {}


def polymarket_price(symbol):
    # Symbol form: <MARKET>_YES.<VENUE> / <MARKET>_NO.<VENUE>
    try:
        head, venue = symbol.rsplit(".", 1)
        market, side = head.rsplit("_", 1)
        if venue.lower() != "polymarket":
            return None
        slug = market.lower().replace("_", "-")
        url = "https://gamma-api.polymarket.com/markets?slug=" + urllib.parse.quote(slug)
        with urllib.request.urlopen(url, timeout=15) as resp:
            rows = json.load(resp)
        if not rows:
            return None
        prices = json.loads(rows[0].get("outcomePrices") or "[]")
        yes = float(prices[0])
        return yes if side.upper() == "YES" else 1.0 - yes
    except Exception:
        return None


def order(symbol, side, qty, state, increment=0.01):
    qty = int(qty / increment) * increment if increment else qty
    body = {
        "client_order_id": f"mf1.{COMMIT8}.{state['n']}",
        "symbol": symbol,
        "asset_class": "prediction",
        "side": side,
        "qty": f"{qty:.8f}".rstrip("0").rstrip("."),
        "type": "market",
        "time_in_force": "gtc",
    }
    print("ORDER", body, "live" if LIVE else "dry-run", flush=True)
    if LIVE:
        try:
            print(call("/v1/orders", body), flush=True)
        except Exception as exc:
            print("order error", repr(exc), flush=True)


def tick():
    account = call("/v1/account")
    equity = float(account.get("equity") or account.get("cash") or 0)
    positions = call("/v1/positions").get("items", [])
    held = {p["symbol"]: p for p in positions if float(p.get("qty") or 0) != 0}
    deployed = sum(abs(float(p.get("market_value") or 0)) for p in held.values())
    state = next_n()
    today = time.strftime("%Y-%m-%d", time.gmtime())
    if state.get("day") != today:
        state.update(day=today, day_start_equity=equity)
        save(state)
    day_ret = equity / state["day_start_equity"] - 1 if state.get("day_start_equity") else 0
    refs = reference_prices()
    # exits first
    for symbol, pos in held.items():
        price = refs.get(symbol) or polymarket_price(symbol)
        if price is not None and (price >= TAKE or price <= STOP):
            order(symbol, "sell", abs(float(pos["qty"])), state)
            state = next_n()
    if day_ret <= DAY_BRAKE or len(held) >= MAX_POS or equity <= 0:
        print(f"tick equity={equity:.2f} held={len(held)} day_ret={day_ret:.4f} no-new-buys",
              flush=True)
        return
    page = call("/v1/instruments?asset_class=prediction&resolution_status=open&limit=200")
    for inst in page.get("instruments", page.get("items", [])):
        if len(held) >= MAX_POS or deployed >= MAX_DEPLOYED * equity:
            break
        symbol = inst.get("symbol", "")
        if symbol in held or inst.get("close_only"):
            continue
        price = refs.get(symbol) or polymarket_price(symbol)
        if price is None or not (LO <= price <= HI):
            continue
        qty = CLIP * equity / price
        order(symbol, "buy", qty, state, float(inst.get("qty_increment") or 0.01))
        held[symbol] = {"qty": qty}
        deployed += CLIP * equity
        state = next_n()
    print(f"tick equity={equity:.2f} held={len(held)} deployed={deployed:.2f}", flush=True)


def main():
    if "--selftest" in sys.argv:
        assert LO < HI < TAKE and STOP < LO and CLIP * MAX_POS <= 0.40
        print("selftest ok")
        return 0
    if len(COMMIT8) != 8:
        print("need COMMIT8 (8 hex of submitted commit)",
              file=sys.stderr)
        return 2
    while True:
        try:
            tick()
        except Exception as exc:  # keep the week-long loop alive
            print("tick error", repr(exc), flush=True)
        time.sleep(int(os.environ.get("TICK_SECONDS", "900")))


if __name__ == "__main__":
    raise SystemExit(main())
