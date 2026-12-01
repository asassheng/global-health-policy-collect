"""Extract only the Smoke Free Places section of three approved Summary pages."""
import argparse
import csv
import os
import re
import sys
import tempfile
import time
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser
from xml.etree.ElementTree import Element, SubElement


ROOT = Path(__file__).resolve().parent
SITE = "https://www.tobaccocontrollaws.org"
COUNTRIES = ("Singapore", "Malaysia", "Philippines")
AGENT = "GlobalHealthClassroom/1.0"
FIELDS = ("country", "topic_text", "url", "updated_date", "accessed_date", "source_mode", "credit")
MONTHS = "January February March April May June July August September October November December".split()
VOID = set("area base br col embed hr img input link meta param source track wbr".split())


class PageTree(HTMLParser):
    """Build a small element tree, preserving text inside inline markup and its tail."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Element("document")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = SubElement(self.stack[-1], tag, dict(attrs))
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        parent = self.stack[-1]
        if len(parent):
            child = parent[-1]
            child.tail = (child.tail or "") + data
        else:
            parent.text = (parent.text or "") + data


def only(nodes, label):
    nodes = list(nodes)
    if len(nodes) != 1:
        raise ValueError(f"{label}: expected one match, got {len(nodes)}")
    return nodes[0]


def text(node):
    return "".join(node.itertext()).strip()


def classes(node):
    return node.get("class", "").split()


def parse_date(label):
    match = re.fullmatch(r"Last updated:\s*([A-Za-z]+) (\d{1,2}), (\d{4})", label)
    if not match or match[1] not in MONTHS:
        raise ValueError(f"Unrecognized update label: {label!r}")
    return date(int(match[3]), MONTHS.index(match[1]) + 1, int(match[2])).isoformat()


def extract(raw, expected_country):
    doc = PageTree()
    doc.feed(raw.decode("utf-8-sig"))
    doc.close()
    country_node = only((h for elem in doc.root.iter() if "content-wrap" in classes(elem)
                         for h in elem.findall("h1") if "h2" not in classes(h)), "country")
    country = text(country_node)
    if country != expected_country:
        raise ValueError(f"Expected {expected_country}, found {country!r}")
    label = only((e for area in doc.root.findall(".//*[@id='legislation_country']")
                  for e in area.iter() if "f-disclaimer" in classes(e)
                  and text(e).startswith("Last updated:")), "Last updated")
    container = only(doc.root.findall(".//*[@id='summary-container']"), "summary-container")
    box = only((n for n in container if "detail-box" in classes(n)), "detail-box")
    heading = only((n for n in box.findall("h4") if text(n) == "Smoke Free Places"), "topic heading")
    children = list(box)
    paragraphs = []
    for node in children[children.index(heading) + 1:]:
        if node.tag == "h4":
            break
        if node.tag != "p" or node.find(".//script") is not None or node.find(".//style") is not None:
            raise ValueError(f"Unexpected element inside topic: {node.tag}; inspect page")
        if text(node):
            paragraphs.append(text(node))
    else:
        raise ValueError("Next section heading missing; verify end of topic")
    if not paragraphs:
        raise ValueError("Empty Smoke Free Places section")
    return country, "\n\n".join(paragraphs), parse_date(text(label))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # A changed address needs a fresh source and robots check.


def request_bytes(url):
    with build_opener(NoRedirect()).open(Request(url, headers={"User-Agent": AGENT}), timeout=25) as response:
        return response.read()


def live_rules():
    url = SITE + "/robots.txt"
    try:
        import ssl
    except ImportError as error:
        raise RuntimeError("实时采集需要支持 HTTPS 的 Python。请先激活 Conda 环境，"
                           "或请 Codex 换用可运行 import ssl 的 Python。") from error
    body = request_bytes(url).decode("utf-8-sig")
    if not re.search(r"(?im)^\s*user-agent\s*:", body):
        raise ValueError("Could not verify robots.txt; use snapshots")
    rules = RobotFileParser(url)
    rules.parse(body.splitlines())
    delay = max(3, rules.crawl_delay(AGENT) or 0)
    rate = rules.request_rate(AGENT)
    if rate and rate.requests:
        delay = max(delay, rate.seconds / rate.requests)
    return rules, delay


def collect(args):
    demo = args.mode == "demo"
    live = args.mode == "live"
    rules, delay = live_rules() if live else (None, 0)
    rows = []
    for country in (("Exampleland",) if demo else COUNTRIES):
        url = f"{SITE}/legislation/{country.lower()}/summary"
        try:
            if live:
                if not rules.can_fetch(AGENT, url):
                    raise ValueError("robots.txt disallows this page")
                time.sleep(delay)
                raw = request_bytes(url)
                accessed = datetime.now(timezone.utc).date().isoformat()
            elif demo:
                raw = (ROOT / "examples" / "teaching.html").read_bytes()
                url = "https://example.org/invented-classroom-fixture"
                accessed = ""  # The fixture has never been retrieved from a website.
            else:
                raw = (args.snapshots / (country.lower() + ".html")).read_bytes()
                accessed = args.accessed_date.isoformat()
            name, body, updated = extract(raw, country)
        except (OSError, ValueError) as error:
            raise ValueError(f"{country} ({url}): {error}") from error
        credit = "Invented classroom example" if demo else f"Campaign for Tobacco-Free Kids | Tobacco Control Laws | {SITE}"
        rows.append(dict(country=name, topic_text=body, url=url, updated_date=updated,
                         accessed_date=accessed, source_mode=args.mode, credit=credit))
    return rows


def save(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8-sig", newline="", delete=False,
                                     dir=path.parent) as out:
        temporary = Path(out.name)
    try:
        with temporary.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("demo", "live", "snapshots"))
    parser.add_argument("--snapshots", type=Path, help="Folder with the three country HTML files")
    parser.add_argument("--accessed-date", type=date.fromisoformat, help="Original snapshot date, YYYY-MM-DD")
    parser.add_argument("--out", type=Path, help="Override outputs/<mode>/policies.csv")
    args = parser.parse_args()
    if args.mode == "snapshots" and not (args.snapshots and args.accessed_date):
        parser.error("snapshots needs --snapshots DIR and --accessed-date ORIGINAL_DATE")
    if args.mode != "snapshots" and (args.snapshots or args.accessed_date):
        parser.error("--snapshots and --accessed-date apply only to snapshots mode")
    target = args.out or ROOT / "outputs" / args.mode / "policies.csv"
    try:
        rows = collect(args)
        save(rows, target)
    except (OSError, ValueError, RuntimeError) as error:
        sys.exit(f"FAILED; no new CSV was saved.\n{error}")
    print(f"{args.mode}: {len(rows)} row(s) -> {target}")
    for row in rows:
        print(row["country"], row["updated_date"], row["url"])


if __name__ == "__main__":
    main()
