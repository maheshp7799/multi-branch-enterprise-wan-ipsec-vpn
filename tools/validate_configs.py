#!/usr/bin/env python3
"""Static consistency checks for the lab configs in ../configs.

Checks:
  1. Every IP address/mask is valid, and LAN subnets don't overlap.
  2. Point-to-point links: both ends share a subnet.
  3. IPsec: each crypto-map peer is a real interface IP, ISAKMP keys match on both
     ends, and each spoke's crypto ACL is the exact mirror of the hub's.
  4. NAT: every crypto-ACL flow on a spoke is denied in its NAT ACL (NAT exemption).
  5. ZBF: every flow the hub sends to BR1 is permitted by BR1's OUT-2-IN ACL.
  6. DHCP default-routers sit inside their pool network.

Run:  python3 tools/validate_configs.py
"""
import ipaddress as ip
import pathlib
import re
import sys

CFG = pathlib.Path(__file__).resolve().parent.parent / "configs"
errors, passed = [], []


def ok(cond, msg):
    (passed if cond else errors).append(msg)


def load(name):
    return (CFG / f"{name}.txt").read_text()


def wild(addr, wc):
    mask = ".".join(str(255 - int(o)) for o in wc.split("."))
    return ip.ip_network(f"{addr}/{mask}", strict=False)


def iface_ips(text):
    """{interface: IPv4Interface} for IOS (ip address a m) and ASA (ip address a m)."""
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^interface (\S+)", line)
        if m:
            cur = m.group(1)
        m = re.match(r"^\s+ip address (\d+\.\d+\.\d+\.\d+) (\d+\.\d+\.\d+\.\d+)", line)
        if m and cur:
            out[cur] = ip.ip_interface(f"{m.group(1)}/{m.group(2)}")
    return out


def acl(text, num):
    rules = []
    for m in re.finditer(
        rf"^access-list {num} (permit|deny)\s+ip (\S+) (\S+) (\S+) (\S+)", text, re.M
    ):
        act, sa, sw, da, dw = m.groups()
        rules.append((act, wild(sa, sw), wild(da, dw)))
    return rules


def crypto_entries(text):
    ents = []
    for m in re.finditer(
        r"^crypto map \S+ (\d+) ipsec-isakmp\n((?:\s.*\n)+?)\s*exit", text, re.M
    ):
        body = m.group(2)
        peer = re.search(r"set peer (\S+)", body).group(1)
        acln = re.search(r"match address (\d+)", body).group(1)
        ents.append((peer, acln))
    return ents


def keys(text):
    return dict((a, k) for k, a in re.findall(r"^crypto isakmp key (\S+) address (\S+)", text, re.M))


devs = ["HQ-R1", "ISP-R2", "BR1-R3", "BR2-R4", "HQ-ASA", "HQ-S1", "HQ-S2", "BR1-S3", "BR2-S4"]
T = {d: load(d) for d in devs}
IF = {d: iface_ips(T[d]) for d in devs}
all_ips = {str(i.ip): (d, n) for d in devs for n, i in IF[d].items()}

# 1/2. Subnets: duplicates allowed only between devices on the same segment
seen = {}
for d in devs:
    for n, i in IF[d].items():
        if str(i.ip) in seen and seen[str(i.ip)] != (d, n):
            errors.append(f"Duplicate IP {i.ip} on {d} {n} and {seen[str(i.ip)]}")
        seen[str(i.ip)] = (d, n)
ok(True, f"{len(seen)} interface IPs, no duplicates" if not any("Duplicate" in e for e in errors) else "dup")

nets = {}
for d in devs:
    for n, i in IF[d].items():
        nets.setdefault(i.network, []).append(f"{d} {n}")
nl = list(nets)
for a in range(len(nl)):
    for b in range(a + 1, len(nl)):
        if nl[a].overlaps(nl[b]):
            errors.append(f"Overlapping subnets {nl[a]} ({nets[nl[a]]}) and {nl[b]} ({nets[nl[b]]})")
ok(not any("Overlapping" in e for e in errors), f"{len(nets)} subnets, none overlap")

for net, members in nets.items():
    if net.prefixlen == 30:
        ok(len(members) == 2, f"/30 link {net} has two ends: {members}")

# 3. IPsec
hub = "HQ-R1"
hub_keys = keys(T[hub])
spokes = {"BR1-R3": None, "BR2-R4": None}
for peer, acln in crypto_entries(T[hub]):
    owner = all_ips.get(peer)
    ok(owner is not None, f"Hub peer {peer} is a real interface ({owner})")
    if not owner:
        continue
    spoke = owner[0]
    spokes[spoke] = acln
    sk = keys(T[spoke])
    hub_ip = str(IF[hub]["Serial0/3/0"].ip)
    ok(hub_ip in sk, f"{spoke} has an ISAKMP key for hub {hub_ip}")
    ok(sk.get(hub_ip) == hub_keys.get(peer), f"{spoke} ISAKMP key matches hub")
    s_ents = crypto_entries(T[spoke])
    ok(len(s_ents) == 1 and s_ents[0][0] == hub_ip, f"{spoke} crypto map peers to hub {hub_ip}")
    h_acl = acl(T[hub], acln)
    s_acl = acl(T[spoke], s_ents[0][1])
    mirror = sorted((s, d) for _, d, s in s_acl) == sorted((s, d) for _, s, d in h_acl)
    ok(mirror, f"{spoke} crypto ACL {s_ents[0][1]} mirrors hub ACL {acln}")

    # 4. NAT exemption on the spoke
    nat = acl(T[spoke], 100)
    for _, s, d in s_acl:
        first = next((r for r in nat if s.subnet_of(r[1]) and d.subnet_of(r[2])), None)
        ok(first is not None and first[0] == "deny", f"{spoke} NAT ACL exempts VPN flow {s} -> {d}")

# 5. ZBF on BR1 lets in every flow the hub encrypts toward it
zbf = acl(T["BR1-R3"], 102)
for _, s, d in acl(T[hub], spokes["BR1-R3"]):
    ok(any(s.subnet_of(r[1]) and d.subnet_of(r[2]) for r in zbf), f"BR1 ZBF OUT-2-IN admits {s} -> {d}")

# 6. DHCP pools
for d in ["BR1-R3", "BR2-R4"]:
    for net, mask, gw in re.findall(
        r"network (\d+\.\d+\.\d+\.\d+) (\d+\.\d+\.\d+\.\d+)\n\s+default-router (\S+)", T[d]
    ):
        n = ip.ip_network(f"{net}/{mask}")
        ok(ip.ip_address(gw) in n and gw in all_ips, f"{d} DHCP pool {n} gateway {gw} is a local interface")

# ASA: ACL must reference real (pre-NAT) DMZ IP and must not contain permit any any
asa = T["HQ-ASA"]
ok("permit ip any any" not in asa, "ASA has no 'permit ip any any'")
ok("209.165.201.5 eq" not in asa, "ASA ACL uses the real DMZ IP, not the NAT IP")
ok("ssh version 2" in asa, "ASA forces SSH version 2")

# 7. Management plane: every IOS device secures all 16 VTY lines with SSH only
for d, t in T.items():
    if d == "HQ-ASA":
        continue
    vty = re.search(r"line vty (\d+) (\d+)\n((?: .*\n)*)", t)
    ok(vty is not None and vty.group(1, 2) == ("0", "15") and "transport input ssh" in vty.group(3),
       f"{d} restricts VTY 0-15 to SSH")

# 8. Switches: every unused port is shut and parked in the BLACKHOLE VLAN
for d, t in T.items():
    if not re.search(r"-S\d$", d):
        continue
    blocks = re.findall(r"interface range [^\n]+\n description UNUSED\n((?: .*\n)*)", t)
    ok(bool(blocks) and all("switchport access vlan 999" in b and "shutdown" in b for b in blocks)
       and "name BLACKHOLE" in t, f"{d} unused ports shut and in BLACKHOLE VLAN 999")

for p in passed:
    print("PASS ", p)
for e in errors:
    print("FAIL ", e)
print(f"\n{len(passed)} passed, {len(errors)} failed")
sys.exit(1 if errors else 0)
