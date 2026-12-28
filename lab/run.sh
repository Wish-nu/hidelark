#!/usr/bin/env bash
# Browse the same three pages with ordinary Firefox and with the private settings, and
# record each round from the internet provider's seat. Everything stays inside this machine.
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "Run this with sudo."; exit 1; }
FIREFOX=${FIREFOX:-$(command -v firefox || true)}
[ -n "$FIREFOX" ] || { echo "Set FIREFOX to the path of Firefox."; exit 1; }
for tool in ip tshark tcpdump certutil go; do
  command -v $tool >/dev/null || { echo "Missing: $tool"; exit 1; }
done
WORK=$PWD/work
# OWN_BUILD is the path of a Hidelark made with own-build. It then takes the private rounds,
# with no settings or add-on written from outside, so the lab tests what is inside it.
export OWN_BUILD=${OWN_BUILD:-}
# Name one or more rounds to repeat only those.
ROUNDS=("$@"); [ $# -gt 0 ] || ROUNDS=(ordinary private dns-cut-off button-ordinary button-private)
mkdir -p "$WORK"
SERVER=$WORK/labserver
(cd server && go build -o "$SERVER" .)

PIDS=()
clean() {
  for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null || true; done
  wait 2>/dev/null || true
  for space in pb-home pb-isp pb-web; do ip netns del $space 2>/dev/null || true; done
  rm -rf /etc/netns/pb-home "$WORK"/profile-*
}
trap clean EXIT

# home (your computer)  <->  isp (the provider, recording)  <->  web (the sites)
for space in pb-home pb-isp pb-web; do ip netns add $space; ip -n $space link set lo up; done
ip link add home0 netns pb-home type veth peer name isp0 netns pb-isp
ip link add web0 netns pb-web type veth peer name isp1 netns pb-isp
ip -n pb-home addr add 10.77.0.2/24 dev home0; ip -n pb-home link set home0 up
ip -n pb-isp addr add 10.77.0.1/24 dev isp0;   ip -n pb-isp link set isp0 up
ip -n pb-isp addr add 10.78.0.1/24 dev isp1;   ip -n pb-isp link set isp1 up
ip -n pb-web addr add 10.78.0.2/24 dev web0;   ip -n pb-web link set web0 up
for address in 9.9.9.9 203.0.113.10 203.0.113.20 203.0.113.30 203.0.113.40 203.0.113.50 203.0.113.60 203.0.113.70; do
  ip -n pb-web addr add $address/32 dev web0
  ip -n pb-isp route add $address via 10.78.0.2
done
ip -n pb-home route add default via 10.77.0.1
ip -n pb-web route add default via 10.78.0.1
ip netns exec pb-isp sysctl -qw net.ipv4.ip_forward=1
# Some machines have IPv6 switched off. The lab then tests IPv4 only.
if [ -e /proc/net/if_inet6 ]; then
ip netns exec pb-isp sysctl -qw net.ipv6.conf.all.forwarding=1
ip -n pb-home addr add 2001:db8:77::2/64 dev home0 nodad; ip -n pb-isp addr add 2001:db8:77::1/64 dev isp0 nodad
ip -n pb-isp addr add 2001:db8:78::1/64 dev isp1 nodad;   ip -n pb-web addr add 2001:db8:78::2/64 dev web0 nodad
for address in 2001:db8::50 2001:db8::60; do
  ip -n pb-web addr add $address/128 dev web0 nodad
  ip -n pb-isp route add $address via 2001:db8:78::2
done
ip -n pb-home route add default via 2001:db8:77::1
ip -n pb-web route add default via 2001:db8:78::1
fi
mkdir -p /etc/netns/pb-home
echo "nameserver 10.77.0.1" > /etc/netns/pb-home/resolv.conf

# The third round cuts off encrypted DNS, to check that nothing falls back to ordinary DNS.
# The button rounds check what the provider button says, with leaks to report and without.
for mode in "${ROUNDS[@]}"; do
  OUT=$WORK/$mode
  mkdir -p "$OUT"
  PROFILE=$(mktemp -d "$WORK/profile-XXXXXX")
  "$SERVER" -role key -ech "$OUT/ech.key"
  ip netns exec pb-isp "$SERVER" -role dns -ech "$OUT/ech.key" & dns=$!
  ip netns exec pb-web "$SERVER" -ech "$OUT/ech.key" -ca "$OUT/ca.pem" -log "$OUT/visits.jsonl" & web=$!
  ip netns exec pb-isp tcpdump -q -U -i isp0 -w "$OUT/capture.pcap" 2>/dev/null & tap=$!
  PIDS=($dns $web $tap)
  # Remove the route first: "unreachable" would otherwise stay in place for the rounds after it.
  ip -n pb-isp route del 9.9.9.9 2>/dev/null || ip -n pb-isp route del unreachable 9.9.9.9
  if [ $mode = dns-cut-off ]; then ip -n pb-isp route add unreachable 9.9.9.9
  else ip -n pb-isp route add 9.9.9.9 via 10.78.0.2; fi
  sleep 1
  certutil -N -d "sql:$PROFILE" --empty-password
  certutil -A -d "sql:$PROFILE" -n lab -t C,, -i "$OUT/ca.pem"
  program=$FIREFOX
  if [ -n "$OWN_BUILD" ] && [[ $mode != *ordinary ]]; then program=$OWN_BUILD; fi
  echo "Browsing with $mode settings..."
  ip netns exec pb-home env -u HTTPS_PROXY -u https_proxy -u HTTP_PROXY -u http_proxy -u ALL_PROXY -u all_proxy HOME="$PROFILE" python3 visit.py "$program" $mode "$PROFILE" "$OUT/pages.json"
  sleep 1
  kill $tap $web $dns; wait $tap $web $dns 2>/dev/null || true
  PIDS=()
  rm -rf "$PROFILE"
done
python3 compare.py work
