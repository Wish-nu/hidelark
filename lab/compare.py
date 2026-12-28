#!/usr/bin/env python3
"""Compare the lab recordings, side by side."""
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import provider_view  # noqa: E402

VISITED = {"ordinary-shop.test", "private-clinic.test", "plain-site.test"}
TRACKER = "trackertest.org"
MODES = ("ordinary", "private", "dns-cut-off")


def facts(folder):
    seen = provider_view.read_capture(str(folder / "capture.pcap"))
    visits = [json.loads(line) for line in (folder / "visits.jsonl").read_text().splitlines()]
    pages = json.loads((folder / "pages.json").read_text())
    everything = set(seen["lookups"]) | set(seen["names"])
    everything |= {page.split("/")[2] for page in seen["pages"]}
    tracker = [visit for visit in visits if visit["site"] == TRACKER]
    return {
        "Visited names readable in lookups": sorted(VISITED & set(seen["lookups"])),
        "Visited names readable anywhere": sorted(VISITED & everything),
        "Unencrypted pages readable": seen["pages"],
        "Other names readable": sorted(everything - VISITED),
        "Clinic name hidden from the provider": any(
            visit["site"] == "private-clinic.test" and visit["hidden_name"] for visit in visits),
        "Times the tracker loaded": len(tracker),
        "Tracker recognised you on a second site": any("id=" in visit["cookie"] for visit in tracker),
        "Server addresses readable": len(seen["addresses"]),
        "Pages": [f"{page['page']} -> {page['title'] or page['problem']}" for page in pages],
    }


def check_button(folder):
    """Compare what the button told the user with what was really on the wire."""
    capture = provider_view.read_capture(str(folder / "capture.pcap"))
    lookups, names = set(capture["lookups"]), set(capture["names"])
    pages = [page.split("/")[2] for page in capture["pages"]]
    wrong = []
    checked = 0
    for page in json.loads((folder / "pages.json").read_text()):
        button = page.get("button")
        if not button:
            continue
        site = page["page"].split("/")[2].replace("moved-site", "www.moved-site")
        if button["site"] != site:
            wrong.append(f"{site}: the button described {button['site']} instead")
            continue
        truth = {"The lookup": site in lookups, "Name in the connection": site in names or site in pages,
                 "The page itself": site in pages}
        for question, readable in truth.items():
            said = button["rows"].get(question)
            if said == "Not known":
                continue
            checked += 1
            if (said == "Readable") != readable:
                wrong.append(f"{site}, {question}: button said {said}, recording says readable={readable}")
        address = button["rows"].get("The server's address", "")
        checked += 1
        if address not in capture["addresses"]:
            wrong.append(f"{site}: address {address} is not in the recording")
    start = json.loads((folder / "start.json").read_text())
    for name, said in start["names"].items():
        checked += 1
        readable = name in lookups | names or name in pages
        if (said == "Readable") != readable:
            wrong.append(f"{name}: start page said {said}, recording says readable={readable}")
    return checked, wrong


TITLES = {"ordinary": "Ordinary Firefox", "private": "Private settings",
          "dns-cut-off": "Private, encrypted DNS cut off"}
STYLE = """body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f5f6f4;color:#1d2521}
main{max-width:1080px;margin:auto;padding:40px 24px}h1{font-size:30px;margin:0 0 8px}
p{max-width:65ch}table{width:100%;border-collapse:collapse;background:#fff;margin-top:24px}
th,td{text-align:left;vertical-align:top;padding:14px 16px;border-bottom:1px solid #dde2de;width:25%}
thead th{border-bottom:2px solid #1d2521}tbody th{font-weight:600}
.leak{color:#a3341f}.fine{color:#25633f}td div{overflow-wrap:anywhere;font-size:15px}"""


def cell(value):
    """Leaks in red, nothing readable in green. The words say the same as the colour."""
    if not value:
        return '<td class="fine">Nothing</td>'
    return '<td class="leak">' + "".join(f"<div>{html.escape(item)}</div>" for item in value) + "</td>"


def report(result):
    rows = ["Visited names readable anywhere", "Unencrypted pages readable", "Other names readable"]
    body = "".join(f"<tr><th>{row}</th>" + "".join(cell(result[m][row]) for m in MODES) + "</tr>"
                   for row in rows)
    counts = "".join(f"<td>{result[m]['Times the tracker loaded']}</td>" for m in MODES)
    addresses = "".join(f"<td>{result[m]['Server addresses readable']}</td>" for m in MODES)
    heads = "".join(f"<th>{TITLES[m]}</th>" for m in MODES)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>What the provider saw</title>
<style>{STYLE}</style><main><h1>What the provider saw</h1>
<p>The same three made-up sites, visited in a closed lab and recorded from the internet
provider's seat. When encrypted DNS is cut off, pages fail to open instead of leaking names.</p>
<table><thead><tr><th></th>{heads}</tr></thead><tbody>{body}
<tr><th>Times the tracker loaded</th>{counts}</tr>
<tr><th>Server addresses readable</th>{addresses}</tr></tbody></table></main></html>"""


def main():
    work = Path(sys.argv[1])
    result = {mode: facts(work / mode) for mode in MODES}
    (work / "result.json").write_text(json.dumps(result, indent=2))
    (work / "report.html").write_text(report(result), encoding="utf-8")
    for question in result["ordinary"]:
        print(f"\n{question}")
        for mode in MODES:
            print(f"  {mode:12} {result[mode][question]}")
    print("\nDoes the provider button tell the truth?")
    failed = False
    for mode in ("button-ordinary", "button-private"):
        if not (work / mode / "pages.json").exists():
            continue
        checked, wrong = check_button(work / mode)
        failed = failed or bool(wrong) or not checked  # no answers is a broken test, not a pass
        print(f"  {mode:15} {checked} answers checked, {len(wrong)} wrong")
        for line in wrong:
            print(f"    {line}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
