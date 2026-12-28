# PMUS read-only client skeleton (OPS-69)

`pmus_client.py` is a deliberately narrow client for the Polymarket US
(QCX) Retail API:

- **Public reads, no key** — `list_markets`, `get_market_by_slug`,
  `get_bbo`, `get_book` against `https://gateway.polymarket.us`.
- **Authenticated reads** — `get_positions`, `get_balances` against
  `https://api.polymarket.us`, signed with the documented Ed25519
  scheme (headers `X-PM-Access-Key` / `X-PM-Timestamp` /
  `X-PM-Signature` over `timestamp + method + path`).
- **Orders** — `create_order` is a stub that raises. It is behind the
  deliberate-enablement lock (`LIVE.LOCK` in this directory plus the
  `PMUS_API_PATH_LIVE` env flag) and refuses even when unlocked: live
  orders are owner-run (`../SUBMIT-PACKAGE.md`) or go through the
  OPS-27 dark wrapper. This skeleton never places an order.

Credentials are referenced by Secret Manager entry **name** only
(`polymarket-us-key-id` / `polymarket-us-private-key`, see
`CredentialRefs`). At runtime the values are expected in the
environment (`POLYMARKET_KEY_ID` / `POLYMARKET_SECRET_KEY`), placed
there by the owner's secure flow — never read from files, never
printed or logged.

## Tests

```bash
~/.build1-venv/bin/python -m pytest tests/ -q
```

Offline: fixtures + a fake transport; the signing test uses a
throwaway in-test key and verifies the signature against the
documented message format.

## Relationship to existing code

This skeleton does not replace the working tools: `pm.py` /
`submit_order.py` in `~/workspace/polymarket-us/` (read/preview CLI
and the owner-run submit script, built on the official
`polymarket-us` SDK) and the OPS-27 venue package (recorder,
crosswalk, dark order path) all stand. The skeleton exists so the
API-path prep has a self-contained, fixture-tested reference for the
signing scheme and the read surface, independent of SDK internals.
