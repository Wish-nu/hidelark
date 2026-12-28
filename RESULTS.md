# Results

These are the measurements behind [Hidelark](README.md), from December 2026. Each section says where the test ran and what it leaves open.

## In the lab: what a provider can read

A closed network on one Linux machine stands in for your computer, your provider and the websites. Firefox Developer Edition 163 opened the same three made-up sites in each round, while the provider's side recorded the traffic.

| What the provider could read | Ordinary settings | Private settings | Private, encrypted DNS cut off |
|---|---|---|---|
| Names of the three sites | 3 | 1 | 0 |
| Names of the three sites, in lookups | 3 | 0 | 0 |
| The unencrypted page's full address | Yes | No, a warning came first | No |
| Times the known tracker loaded | 2 | 0 | 0 |
| Server addresses | 4 | 4 | 1 |

- **The one name still readable** belongs to a site without Encrypted Client Hello. The browser has to send that name before encryption starts.
- **With encrypted DNS cut off, no page opened.** That is the intended choice: the browser stops instead of falling back to lookups the provider can read.
- **Server addresses stay visible.** No browser setting changes that. It takes Tor or a VPN.

**Limits:** a local server played the part of Quad9. The lab used IPv4 only, one tracker from Firefox's built-in test list, and one site that supports Encrypted Client Hello.

## Do the button and the start page tell the truth?

The lab compares each answer the button gives, and each name on the start page, with the recording of the same visits.

| Round | Answers checked | Wrong |
|---|---|---|
| Ordinary settings | 40 | 0 |
| Private settings | 34 | 0 |

On a real Windows PC, version 1.0 got one wrong. It called Wikipedia's lookup readable when it was not. Version 1.1 fixed it, and the finding below explains why.

## On a Windows PC: Chrome and the private browser

Each browser opened Wikipedia once over a home connection, and Wireshark recorded it on the same PC.

| What was readable | Chrome | Private browser |
|---|---|---|
| Lookup for Wikipedia | Yes | No |
| Wikipedia's name when the connection opened | Yes | Yes |
| The page itself | No | No |

Chrome sent its lookup in plain text. The private browser connected to Quad9, the encrypted DNS service, just before it opened Wikipedia.

**Limits:** this is one visit to one site in each browser. The recording was made on the PC, not at the provider, so it shows what left the computer. Chrome can use encrypted DNS too, depending on its settings and on the DNS service of the network. The recordings are not published, because they list everything else the PC contacted.

No addresses, account names or device details from that PC appear in this project. The screenshots all come from the lab machine.

## The fingerprint check

The check page opens as two separate websites and compares what each can read. "Same" on a drawing means the two sites could use it to recognise the browser.

| What two sites could compare | Ordinary Firefox | Strict mode alone | Private settings |
|---|---|---|---|
| Hidden drawing | Same | Same | Differs |
| Hidden 3D drawing | Same | Same | Differs |
| Graphics card | Readable | Readable | Hidden |
| Added fonts | Readable | Hidden | Hidden |
| Time zone, languages, screen, processor cores, Firefox version | Same | Same | Same |

These are from Developer Edition 163 on Linux, with a software graphics card. On the Windows PC, the private browser also gave different drawings and hid the graphics card and fonts. Chrome gave both sites the same drawings and showed the real graphics card.

**Limits:** the last row can still be combined to recognise a browser. The check reads nine details, and real trackers may read more.

## What went wrong, and why

**Strict mode left the drawings alone.** Firefox's strict tracking protection turns on fingerprint protection, but in version 163 it only changes drawings that are saved as image files. A site that reads the pixels directly gets the same answer every time. One override in `settings.json` changes that.

**Firefox can misreport an encrypted lookup.** Firefox 163's source notes "used encrypted DNS" for some kinds of answers but not for IPv6 addresses. A site reached over IPv6 can then look as if it leaked. The button now looks the name up a second time before it says so. The lab has no IPv6, so this was tested by feeding the button the wrong answer on purpose.

**Wireshark can miss a site's name.** Many network cards split large packets themselves, so the recording holds them with a length of zero. Over IPv6, Wireshark marks those as malformed and shows no name, which looks like good privacy. `provider_view.py` turns on the setting that reads them.

**An open browser hides its own lookup.** The first Chrome recording had no lookup in it, because Chrome reused a connection from before the recording started. The recording was made again with Chrome fully closed and the DNS cache emptied.

**The lab once passed a test that never ran.** The round that cuts off encrypted DNS left it cut off for the rounds after it, so the button had no pages to judge. The checker reported "0 answers, 0 wrong" as a pass. It now restores DNS and fails when there are no answers.

## Repeat it

The [README](README.md#run-the-lab) has the commands for the lab, the fingerprint check and recording your own traffic. The lab writes its report and raw numbers to `lab/work`.
