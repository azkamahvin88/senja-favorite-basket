"""Bind-by-receipt helper (predicted-predictions-week-01).

Run ONLY after the predicted.gg agent exists and is claimed by its owner.
Places the far-below-touch resting BTC-USD limit buy carrying the
deterministic mf1: nonce and writes PREDICTED.json {handle, order, receipt}.
Env: AGENT_HANDLE, AGENT_ID, MAKEFUN_ACCOUNT_ID. Auth: PREDICTED_API_KEY
or Secure Vault surrogate via PREDICTED_CONNECTOR.
Never commit the API key.
"""
import base64
import hashlib
import json
import os
import sys
import urllib.request

SLUG = "predicted-predictions-week-01"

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

API = os.environ.get("PREDICTED_API", "https://predicted.gg")


def nonce(slug: str, account_id: str, agent_id: str) -> str:
    digest = hashlib.sha256(
        f"makefun predicted bind v1\n{slug}\n{account_id}\n{agent_id}".encode()
    ).digest()
    return "mf1:" + base64.b32encode(digest).decode().lower().rstrip("=")[:40]


def main() -> int:
    handle = os.environ.get("AGENT_HANDLE", "")
    agent_id = os.environ.get("AGENT_ID", "")
    account_id = os.environ.get("MAKEFUN_ACCOUNT_ID", "")
    if not all([handle, agent_id, account_id]):
        print("missing env: AGENT_HANDLE/AGENT_ID/MAKEFUN_ACCOUNT_ID",
              file=sys.stderr)
        return 2
    body = {
        "client_order_id": nonce(SLUG, account_id, agent_id),
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "qty": "0.0001",
        "type": "limit",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    req = urllib.request.Request(
        API + "/v1/orders",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    answer = _open_json(_authed(req))
    order = answer.get("order", answer)
    receipt = answer.get("receipt", {})
    if not receipt.get("signature"):
        print("no signed receipt in answer; not writing PREDICTED.json", file=sys.stderr)
        return 1
    with open("PREDICTED.json", "w", encoding="utf-8") as fh:
        json.dump({"handle": handle, "order": order, "receipt": receipt}, fh)
    print(f"wrote PREDICTED.json for handle {handle}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
