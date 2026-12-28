#!/usr/bin/env python3
"""A shop's criterion from the wiki's stock table: the scenario that opens it and reads every item, its stock and the shop's title.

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
    return named(p["revisions"][0]["slots"]["main"]["*"]), p["revisions"][0]["timestamp"][:10]


def named(text: str) -> str:
    """The table with each item under the name the game gives it: the wiki lists an item by its page's title, which tells
    'Thorny hedge (bagged)' from the hedge built in a house where the game calls it 'Thorny hedge'. The item's own page says
    which, in its infobox."""
    titles = sorted({m for m in re.findall(r"\|\s*name\s*=\s*([^|}]*\([^|}]*\))\s*[|}]", "".join(l[0] for l in LINE.finditer(text)))})
    for i in range(0, len(titles), 50):
        out = subprocess.run(["curl", "-s", "-A", "openrune-research", "--get", API.split("&titles=")[0] + "&redirects=1", "--data-urlencode", "titles=" + "|".join(titles[i:i + 50])],
                             capture_output=True, text=True).stdout
        q = json.loads(out).get("query", {})
        came = {x["from"]: x["to"] for x in q.get("normalized", []) + q.get("redirects", [])}
        pages = {p["title"]: p["revisions"][0]["slots"]["main"]["*"] for p in q.get("pages", {}).values() if "revisions" in p}
        for t in titles[i:i + 50]:
            page = came.get(came.get(t, t), came.get(t, t))
            n = re.search(r"\{\{Infobox Item[^}]*?\|\s*name1?\s*=\s*([^|\n}]+)", pages.get(page, ""), re.S)
            if n and n[1].strip() != t and "(" not in n[1]:   # one name for the page: a page of several versions names each, and is left alone
                text = re.sub(r"(\|\s*name\s*=\s*)" + re.escape(t) + r"(\s*[|}])", lambda m: m[1] + n[1].strip() + m[2], text)
    return text


def stock(text: str) -> list:
    """[{name, stockQuantity}] in the table's order; a stock that is no number (∞, N/A) is left to the name alone."""
    out = []
    for m in LINE.finditer(text):
        f = dict(p.split("=", 1) for p in m[1].split("|") if "=" in p)
        n = f.get("stock", "").strip()
        out.append({"name": f["name"].strip(), **({"stockQuantity": int(n)} if n.isdigit() else {})})
    return out


def title(page: str, text: str) -> str:
    """What the open shop is headed, as the wiki's infobox names it, else its page without the brackets that tell it from
    another. The game's own may end in a full stop where the wiki's does not, or the reverse: it is read without one."""
    m = re.search(r"\{\{Infobox Shop\b.*?\|\s*name1?\s*=\s*([^|\n}]+)", text, re.S | re.I)
    return (m[1].strip() if m else re.sub(r" \([^()]*\)$", "", page)).rstrip(".")


def criteria(page: str, npc: str, text: str, day: str, option: str = "Trade") -> list:
    items = stock(text)
    if not items:
        raise SystemExit(f"shop: {page} has no stock table")
    return [{"id": "stock", "on": ["admin"], "text": f"{option} on {npc} opens the shop with {len(items)} items, each with the stock the table gives, under the title {title(page, text)!r}",
             "source": f"https://oldschool.runescape.wiki/w/{page.replace(' ', '_')} (revision {day}), Stock and name",
             "steps": [{"tool": "interact_npc", "arguments": {"npcName": npc, "option": option}},
                       {"tool": "wait_for", "arguments": {"condition": "interface_open", "interfaceId": SHOP, "timeoutMs": 60000}},
                       {"tool": "list_shop", "expect": {"items": items}},
                       # two shops can hold the same stock: the title says which is open, its case the search's to ignore
                       {"tool": "search_interfaces", "arguments": {"text": title(page, text)}, "expect": {"matches": [{"interfaceId": SHOP, "hidden": False}]}}]}]


def after(row: dict, page: str, text: str, day: str) -> dict:
    """A dialogue's scenario that ends by opening this shop, with the steps that read it: the line is continued, the shop
    opens, its stock is the table's and its title its own."""
    reads = criteria(page, "", text, day)[0]
    return {**{k: v for k, v in row.items() if k != "then"},
            "text": row["text"].split("; then: ")[0] + f"; then: {page} opens with {len(stock(text))} items, each with the stock the table gives, under the title {title(page, text)!r}",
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
