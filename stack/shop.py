#!/usr/bin/env python3
"""A shop's criterion from the wiki's stock table: the scenario that opens it and reads every item and its stock.

  stack/shop.py <shop page> --npc <npc> [--option Trade] [--file <wikitext>]
Prints criteria as JSON, to write into the change's criteria.json. What the table does not hold as a reading (a price, a
restock) stays for a step the dev adds or a judged criterion.
"""
import argparse
import json
import re
import subprocess
import sys

API = "https://oldschool.runescape.wiki/api.php?action=query&prop=revisions&rvprop=content|timestamp&rvslots=main&format=json&redirects=1&titles="
LINE = re.compile(r"\{\{StoreLine\|([^}]*)\}\}")
SHOP = 300   # the shop interface


def fetch(page: str) -> tuple:
    out = subprocess.run(["curl", "-s", "-A", "openrune-research", API + page.replace(" ", "_")], capture_output=True, text=True).stdout
    p = next(iter(json.loads(out)["query"]["pages"].values()))
    if "revisions" not in p:
        raise SystemExit(f"shop: the wiki has no page {page}")
    return p["revisions"][0]["slots"]["main"]["*"], p["revisions"][0]["timestamp"][:10]


def stock(text: str) -> list:
    """[{name, stockQuantity}] in the table's order; a stock that is no number (∞, N/A) is left to the name alone."""
    out = []
    for m in LINE.finditer(text):
        f = dict(p.split("=", 1) for p in m[1].split("|") if "=" in p)
        n = f.get("stock", "").strip()
        out.append({"name": f["name"].strip(), **({"stockQuantity": int(n)} if n.isdigit() else {})})
    return out


def criteria(page: str, npc: str, text: str, day: str, option: str = "Trade") -> list:
    items = stock(text)
    if not items:
        raise SystemExit(f"shop: {page} has no stock table")
    return [{"id": "stock", "on": ["admin"], "text": f"{option} on {npc} opens the shop with {len(items)} items, each with the stock the table gives",
             "source": f"https://oldschool.runescape.wiki/w/{page.replace(' ', '_')} (revision {day}), Stock",
             "steps": [{"tool": "interact_npc", "arguments": {"npcName": npc, "option": option}},
                       {"tool": "wait_for", "arguments": {"condition": "interface_open", "interfaceId": SHOP, "timeoutMs": 60000}},
                       {"tool": "list_shop", "expect": {"items": items}}]}]


def after(row: dict, page: str, text: str, day: str) -> dict:
    """A dialogue's scenario that ends by opening this shop, with the steps that read it: the line is continued, the shop
    opens, its stock is the table's."""
    reads = criteria(page, "", text, day)[0]
    return {**{k: v for k, v in row.items() if k != "then"},
            "text": row["text"].split("; then: ")[0] + f"; then: {page} opens with {len(reads['steps'][-1]['expect']['items'])} items, each with the stock the table gives",
            "source": row["source"] + "; " + reads["source"],
            "steps": row["steps"] + [{"tool": "continue_dialogue"}, *reads["steps"][1:]]}


def main(a: list) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("page")
    p.add_argument("--npc", required=True)
    p.add_argument("--option", default="Trade")
    p.add_argument("--file")
    a = p.parse_args(a)
    text, day = (open(a.file).read(), "from a file") if a.file else fetch(a.page)
    print(json.dumps(criteria(a.page, a.npc, text, day, a.option), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
