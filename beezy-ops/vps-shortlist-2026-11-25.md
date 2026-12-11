# VPS Shortlist — Kalshi RFQ Recorder Host
Researched 2026-11-25 (prices read 2026-11-26 00:45 UTC). Research only; nothing purchased.

**Workload:** one lightweight Python process, 24/7 under systemd, persistent HTTPS/WebSocket to
api.elections.kalshi.com, small JSONL writes to GCS. Needs 1 vCPU / 1–2 GB RAM / ~20 GB disk,
US region, dedicated IPv4 included, full root. Reliability matters — this replaces a VM that
reboots without warning.

## Ranked shortlist

### 1. OVHcloud US — VPS-1 (2027 range) — **$4.54/mo** ✅ RECOMMENDATION
- 2 vCores, 4 GB RAM, 40 GB NVMe SSD, unlimited traffic (500 Mbps), daily backup included
- US datacenters (Vint Hill, VA / Hillsboro, OR), IPv4 included, full root
- **99.9% SLA** — the only budget finalist here with a contractual SLA, plus free daily backups
- Verified on OVHcloud's own US page today. Catch: price is shown as "starting at $4.54/month";
  confirm at checkout that the no-commitment monthly rate matches (OVH US normally bills the
  list price month-to-month). Even at the JSON-LD ceiling seen on the same page ($5.35) it wins.

### 2. Vultr — Cloud Compute Regular Performance 1 GB — **$5.00/mo** ✅ RUNNER-UP
- 1 vCPU, 1 GB RAM, 25 GB SSD, 1 TB transfer, IPv4 included
- Hourly billing ($0.007/hr) capped at 672 hrs/mo = never more than $5.00; no contract, no setup fee
- Many US regions (Chicago, Dallas, Ashburn-area, Seattle, etc.); mature platform, good uptime record
- Verified on Vultr's own pricing page today. Catches: older-gen Intel/regular SSD at this tier
  (irrelevant for this workload); automatic backups are a +20% add-on ($1) if wanted; bandwidth
  overage is pricey but 1 TB is far above this workload's needs.

### 3. RackNerd — 1 GB KVM special — **$15.98/year (~$1.33/mo)**
- 1 vCPU, 1 GB RAM, 20 GB SSD, 3 TB transfer, 1 dedicated IPv4, full root, many US locations
- Verified on RackNerd's own Black Friday page today; page confirms specials are **lifetime
  recurring** (renew at the same rate). Standing (non-Black-Friday) special is $21.99/yr (~$1.83/mo).
- Catch: cheapest outright, but it's an annual-prepay promo from a budget host — **no formal SLA**,
  support/uptime reputation is a tier below OVH/Vultr. Fine as a spare/backup node; not the pick
  for the primary when the whole point is escaping an unreliable host. Black Friday price is seasonal.

### 4. Akamai / Linode — Shared CPU "Nanode" 1 GB — **$5.00/mo**
- 1 vCPU, 1 GB RAM, 25 GB SSD, 1 TB transfer, IPv4 included; many US regions
- Partially verified: Akamai's pricing page no longer renders a plan grid, but its own billing FAQ
  prices a 1 GB VM at $0.0075/hr (~$5/mo capped). Solid, reputable provider; Vultr matches it with
  a cleaner verified price, so it sits fourth.

### 5. AWS Lightsail — 1 GB bundle — **$7.00/mo**
- 2 vCPUs, 1 GB RAM, 40 GB SSD, 2 TB transfer, static IPv4 included; US regions; AWS reliability
- Verified on AWS's own pricing page today. Catch: the headline $5 Lightsail tier is only
  **0.5 GB RAM** — too tight once Python + Google Cloud libraries are resident. The honest
  Lightsail price for this workload is $7, above the $4–6 frame.

### Special case: Oracle Cloud Always Free — **$0**
- Ampere A1 ARM allocation (Oracle cut it in 2026; current docs indicate ~2 OCPU / 12 GB Always
  Free — still far more than this workload needs), 200 GB storage, 10 TB egress, US home regions.
- Real caveats, not deal-breakers but disqualifying as the *sole* host given the uptime requirement:
  - **Capacity:** free-tier A1 creation frequently fails with "out of host capacity" in popular
    regions, and your home region is fixed at signup.
  - **Idle reclamation:** on free (non-PAYG) accounts Oracle reclaims instances whose CPU, network,
    AND memory 95th-percentile all sit under 20% for 7 days. A quiet recorder can trip this.
    Upgrading to Pay-As-You-Go (card on file, still $0 inside Always Free limits) removes
    reclamation and improves capacity priority — the standard fix.
  - **ARM64:** the recorder's stack (websockets, cryptography, google-cloud-storage) ships
    aarch64 wheels today, so this is low-risk, but any future native dependency is a coin flip
    vs. x86 where it's a non-issue.
  - No SLA, and free accounts carry nonzero termination/reclamation risk by design.
- Verdict: excellent as a free secondary/mirror node (ideally on PAYG), not as the primary.

## Checked and rejected
- **Hetzner Cloud (US):** the famous ~$4.59 CX22 price is dead. Two 2026 price hikes (Apr + Jun)
  took the US entry plan (CPX11, Ashburn/Hillsboro) to **~$20.49/mo + $0.60 IPv4**. EU pricing is
  irrelevant — no cheap US plan exists anymore. (Hetzner's own pages confirm the US catalog is
  CPX-only; the exact $20.49 figure comes from Nov 2026 reads of Hetzner's price API — their
  site renders prices via JS, so treat the figure as near-certain but not screenshot-verified.
  It is 3–4× the budget either way.)
- **Contabo Cloud VPS 4:** headline €5.50/mo is a 24-month prepay effective rate in the EU.
  Real US cost: **~$7.90/mo** (US Central, monthly term) **+ $2.40 setup fee**, 200 Mbit/s port,
  and a long-standing overselling/throttling reputation. Over budget and weaker reliability.
- **DigitalOcean Basic 1 GB ($6/mo):** their pricing page did not render the plan grid today, so
  the $6 figure is **not verified** this run; at $6 it would rank between Linode and Lightsail
  anyway, not change the recommendation.

## Verification key
- Verified on the provider's own page today: OVHcloud, Vultr, RackNerd, Lightsail, Contabo (EUR page).
- Partially verified (provider page FAQ / JS-rendered figures): Linode ($0.0075/hr FAQ example),
  Hetzner US (~$20.49 via price-API reporting).
- Not verified today: DigitalOcean plan grid (page loaded without prices).

## Bottom line
**Buy OVHcloud VPS-1 at $4.54/mo** — most RAM in the frame, real 99.9% SLA, backups included.
**Fallback: Vultr Regular 1 GB at $5.00/mo** flat, hourly-capped, zero surprises.
RackNerd at $15.98/yr is the pick only if price trumps the reliability requirement it was meant to fix.
