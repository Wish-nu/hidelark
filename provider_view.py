#!/usr/bin/env python3
"""Show what an internet provider can read in a recording of network traffic.

Only use this on recordings of your own traffic. Needs tshark, which comes with Wireshark.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

FIELDS = ["dns.qry.name", "tls.handshake.extensions_server_name", "http.host",
          "http.request.uri", "ip.dst", "ipv6.dst"]
# Only packets that open something: a lookup, a connection, or an unencrypted page request.
FILTER = ("(dns.flags.response == 0 && udp.port == 53) || (dns.flags.response == 0 && tcp.port == 53)"
          " || tls.handshake.type == 1 || http.request || (tcp.flags.syn == 1 && tcp.flags.ack == 0 && !icmp)")


def summarise(rows):
    """Turn tshark rows (one list of field values per packet) into what an observer learns."""
    seen = {"lookups": [], "names": [], "pages": [], "addresses": []}

    def add(key, value):
        if value and value not in seen[key]:
            seen[key].append(value)

    for row in rows:
        lookup, name, host, uri, v4, v6 = (row + [""] * len(FIELDS))[:len(FIELDS)]
        add("lookups", lookup.lower())
        add("names", name.lower())
        if host:
            add("pages", f"http://{host}{uri}")
        if not lookup:
            add("addresses", v4 or v6)
    return seen


def find_tshark():
    found = shutil.which("tshark")
    if not found and os.environ.get("ProgramFiles"):
        # Windows: Wireshark's installer does not make tshark available as a command.
        candidate = Path(os.environ["ProgramFiles"]) / "Wireshark" / "tshark.exe"
        found = str(candidate) if candidate.exists() else None
    if not found:
        raise RuntimeError("tshark was not found. Install Wireshark first, and keep TShark ticked.")
    return found


def read_capture(path):
    if not os.path.exists(path):
        raise RuntimeError(f"There is no file called {path} here.")
    # Network cards often split large packets themselves, so the recording has them with no length.
    # Wireshark skips those over IPv6 unless told not to, and site names go missing.
    command = [find_tshark(), "-o", "ip.tso_support:TRUE", "-o", "ipv6.tso_support:TRUE",
               "-r", path, "-Y", FILTER, "-T", "fields", "-E", "separator=/t",
               "-E", "occurrence=f"]
    for field in FIELDS:
        command += ["-e", field]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return summarise(line.split("\t") for line in result.stdout.splitlines())


def describe(seen):
    sections = [
        ("lookups", "Names you looked up (ordinary DNS)"),
        ("names", "Site names shown when a secure connection opened"),
        ("pages", "Whole page addresses, readable because the page was not encrypted"),
        ("addresses", "Server addresses you connected to"),
    ]
    lines = []
    for key, title in sections:
        lines.append(f"{title}: {len(seen[key])}")
        lines += [f"    {value}" for value in seen[key]] or ["    nothing"]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", help="a .pcap or .pcapng file")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        seen = read_capture(args.capture)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(seen, indent=2) if args.json else describe(seen))
    return 0


if __name__ == "__main__":
    sys.exit(main())
