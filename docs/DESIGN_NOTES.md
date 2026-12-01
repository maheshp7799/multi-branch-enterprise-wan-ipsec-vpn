# Design Notes

## Where this design comes from

This lab merges two earlier Packet Tracer projects and redesigns them as one network.

| Source | What it contributed | What changed |
|---|---|---|
| **Enterprise Firewall & VPN lab** (HQ + HCM branch) | ASA with inside/DMZ/outside, static NAT and PAT, R1 as VPN headend, ISP router, HCM branch with ZBF, device and switch hardening | Became HQ + Branch 1. Security bugs fixed (below), and the hub was extended to a second spoke. |
| **branch-office-network-pt** (head office + 2 branches) | VLANs, router-on-a-stick inter-VLAN routing, trunking, router DHCP pools, switch SVI management over SSH, shutting unused ports | Became Branch 2's LAN design. Its private OSPF triangle and public-range transit links (11.0.2.0/30, 12.0.1.0/30) were replaced by ISP links, PAT and IPsec. |

## Key decisions

**Hub-and-spoke VPN, not full mesh.** Each branch has one tunnel to HQ-R1. Branch-to-branch traffic is decrypted at the hub and re-encrypted into the other tunnel ("hairpinning"). To support it, the second line of each crypto ACL carries the other branch's prefix. With N branches this needs N tunnels instead of N(N−1)/2.

**Tunnels protect the HQ public /28.** The ASA PATs inside users before traffic reaches HQ-R1, so the crypto ACLs use 209.165.201.0/28. A production design would add a NAT exemption (twice NAT) on the ASA and protect 192.168.1.0/24 directly. That support is limited on Packet Tracer's ASA, so it's left as a future improvement.

**ISP knows only public/WAN routes.** ISP-R2 has no routes to any branch LAN. Branch traffic reaches the Internet only through PAT and reaches other sites only through the VPN.

**Separate ACLs per job on BR1-R3.** 100 = NAT, 101/102 = ZBF, 110 = crypto. The original lab reused ACL 110 for both VPN and ZBF, which broke crypto ACL mirroring.

**Summarizable Branch 2 addressing.** STAFF 172.16.30.0/24 + ADMIN 172.16.31.0/24 = 172.16.30.0/23. Each ACL needs one line for the whole branch.

## Bugs fixed from the original firewall/VPN lab

| Original | Problem | Fix |
|---|---|---|
| ASA `access-list out-in permit ip any any` | Allowed all Internet traffic in, which made the other rules pointless | Removed. Only specific services to the DMZ server are allowed. |
| ASA `dmz2in` permit DMZ → inside | A compromised DMZ host could reach the inside LAN | Removed. Security levels block 50 → 100. |
| ASA RADIUS rule to 209.165.201.5 | ASA 8.3+ ACLs match the real IP, so the rule never matched | Uses 192.168.2.10 |
| R3 ACL 110 shared by VPN and ZBF | Crypto ACL no longer mirrored R1's | Separate ACLs 101/102 for the ZBF |
| R3 out→in zone-pair used the in→out policy | Could let new outside sessions into the LAN | OUT-2-IN admits only decrypted VPN traffic |
| /28 masks on R2/R3 LAN interfaces | Server1 (.20) was outside its own subnet | /24 |
| ISP route 192.168.0.0/16 → HQ | Leaked private routes and bypassed NAT | Removed |
| No RSA key on ASA | SSH to the ASA couldn't work | `crypto key generate rsa` added |
| VLAN 99 not created, unused ports up, no switch hostnames | Didn't match the implementation plan | Added |
| DHCP pool overlapped static PCs | Possible address conflicts | Pool moved to .50–.100 |
| Only VTY 0–4 configured | Lines 5–15 kept default settings, so remote access wasn't consistently limited to SSH | `line vty 0 15` with SSH only on every IOS device |
| Unused switch ports left in VLAN 1 | On HQ switches VLAN 1 is the user LAN, so re-enabling a port joined it directly | Unused ports set to access mode in BLACKHOLE VLAN 999 and shut |
| ASA SSH version not set | SSH v1 could be negotiated | `ssh version 2` |

## Future improvements

- ASA twice-NAT exemption so tunnels carry 192.168.1.0/24 natively
- ZBF on BR2-R4 and an inter-VLAN ACL (STAFF may not reach ADMIN)
- IKEv2 / DH group 14+ and RSA 2048 on platforms that support them
- GRE-over-IPsec or DMVPN so routing protocols can run across the tunnels
- Syslog/NTP server in the DMZ for centralized logging

## Credits

- **branch-office-network-pt**, Copyright (c) 2024 Ashan Weerasinghe, MIT License. The Branch 2 VLAN, trunk, DHCP and SVI design is adapted from it. See [LICENSE](../LICENSE).
- **Enterprise Firewall & VPN lab** (HQ/HCM, CCNA Security-style lab). HQ and Branch 1 are adapted from it.
