#!/usr/bin/env python3
"""DNS MX Provider Router (Google Workspace vs. M365 vs. Proofpoint/Mimecast) & EU /impressum Enricher.

Usage:
    export APIFY_TOKEN="apify_api_..."
    python client.py --domains stripe.com,shopify.com,siemens.com
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.request
from typing import Any

STANDBY_URL = "https://api.apify.com/v2/acts/api_scope~contact-details-tech-stack-scraper/run-sync-get-dataset-items"
ENTERPRISE_GATEWAYS = {"proofpoint", "mimecast", "barracuda", "cisco", "sophos"}


def classify_domains(token: str, domains: list[str], force_live: bool = False) -> dict[str, list[dict[str, Any]]]:
    payload = {
        "domains": domains,
        "fetch_contact_page": True,
        "force_live": force_live,
    }
    req = urllib.request.Request(
        STANDBY_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        rows = data if isinstance(data, list) else (data.get("items") or [])

    buckets: dict[str, list[dict[str, Any]]] = {
        "safe_google_workspace": [],
        "caution_microsoft_365": [],
        "enterprise_gateway_manual": [],
        "other_or_no_mx": [],
    }
    for r in rows:
        prov = str(r.get("mxProvider") or "").lower()
        if not r.get("mxValid"):
            buckets["other_or_no_mx"].append(r)
        elif prov in ENTERPRISE_GATEWAYS:
            buckets["enterprise_gateway_manual"].append(r)
        elif "google" in prov:
            buckets["safe_google_workspace"].append(r)
        elif "microsoft" in prov or "365" in prov:
            buckets["caution_microsoft_365"].append(r)
        else:
            buckets["other_or_no_mx"].append(r)
    return buckets


def main() -> None:
    ap = argparse.ArgumentParser(description="Route cold-email domains by DNS MX gateway before sending.")
    ap.add_argument("--domains", required=True, help="Comma-separated domains")
    ap.add_argument("--force-live", action="store_true")
    args = ap.parse_args()

    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token:
        raise SystemExit("Set APIFY_TOKEN first (free trial: https://apify.com/api_scope/contact-details-tech-stack-scraper)")

    buckets = classify_domains(token, [d.strip() for d in args.domains.split(",") if d.strip()], args.force_live)
    for bucket, rows in buckets.items():
        print(f"\n=== {bucket} ({len(rows)}) ===")
        for r in rows:
            print(f"  {r.get('domain','?'):<28} mx={r.get('mxProvider','none'):<18} email={r.get('primaryEmail','')}")


if __name__ == "__main__":
    main()
