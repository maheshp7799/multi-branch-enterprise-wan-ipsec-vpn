# Build Guide

## 1. Devices

| Name | Model | Extra modules |
|---|---|---|
| HQ-R1 | 2911 | HWIC-2T in slot 0/3 (power off to insert) |
| ISP-R2 | 2911 | HWIC-2T in slot 0/3 |
| BR1-R3 | 2911 | HWIC-2T in slot 0/3 |
| BR2-R4 | 2911 | - |
| HQ-ASA | ASA 5506-X | - |
| HQ-S1, HQ-S2, BR1-S3, BR2-S4, DMZ-SW, ISP-SW | 2960-24TT | - |
| PC-In-1, PC-In-2, PC-HCM, PC-Staff, PC-Admin, PC-Internet | PC-PT | - |
| DMZ server, Server 0, Server1 | Server-PT | - |

## 2. Cabling

| From | Port | To | Port | Cable |
|---|---|---|---|---|
| HQ-R1 | S0/3/0 | ISP-R2 | S0/3/0 | Serial DCE (DCE at ISP) |
| ISP-R2 | S0/3/1 | BR1-R3 | S0/3/1 | Serial DCE (DCE at ISP) |
| ISP-R2 | G0/0 | BR2-R4 | G0/1 | Copper straight-through |
| ISP-R2 | G0/1 | ISP-SW | F0/24 | Straight-through |
| ISP-SW | F0/1 | PC-Internet | Fa0 | Straight-through |
| HQ-R1 | G0/0 | HQ-ASA | G1/2 | Straight-through |
| HQ-ASA | G1/3 | HQ-S1 | F0/24 | Straight-through |
| HQ-ASA | G1/1 | DMZ-SW | F0/24 | Straight-through |
| DMZ-SW | F0/1 / F0/2 | DMZ server / Server 0 | Fa0 | Straight-through |
| HQ-S1 | F0/23 | HQ-S2 | F0/23 | Crossover |
| HQ-S1 | F0/1 | PC-In-1 | Fa0 | Straight-through |
| HQ-S2 | F0/1 | PC-In-2 | Fa0 | Straight-through |
| BR1-R3 | G0/0 | BR1-S3 | F0/24 | Straight-through |
| BR1-S3 | F0/1 / F0/2 | PC-HCM / Server1 | Fa0 | Straight-through |
| BR2-R4 | G0/0 | BR2-S4 | F0/24 | Straight-through |
| BR2-S4 | F0/1 | PC-Staff | Fa0 | Straight-through |
| BR2-S4 | F0/2 | PC-Admin | Fa0 | Straight-through |

## 3. Build order

1. **Addressing and Layer 2.** Paste the switch configs, then the interface sections of each router and the ASA. Ping across each link.
2. **Routing.** Add the default and static routes and OSPF. Every router should now reach 10.10.10.1, 10.20.20.2 and 10.30.30.2.
3. **Hardening.** Add SSH, AAA, banners and login block. Test SSH (`ssh -l admin01 <ip>`) from a PC.
4. **Security license.** Enable `securityk9` on HQ-R1, BR1-R3 and BR2-R4, then save and reload.
5. **NAT and firewalls.** Configure ASA NAT/ACL/MPF, branch PAT, and the BR1 ZBF.
6. **VPN.** Configure ISAKMP, transform set, crypto ACLs and crypto maps. Ping across sites to bring up the tunnels.
7. **Hosts.** Set PCs to DHCP. Configure servers statically and turn on HTTP, DNS and AAA (RADIUS client 209.165.201.1, key `radiuskey123`) on the DMZ server.

Each file in `configs/` follows this order already, so pasting a whole file in one go also works.

## 4. Verification checklist

Run each test and record a screenshot in `docs/screenshots/`.

| # | Test | Expected |
|---|---|---|
| 1 | PC-In-1 `ipconfig` | 192.168.1.50+ from ASA DHCP |
| 2 | PC-Staff / PC-Admin `ipconfig` | 172.16.30.x / 172.16.31.x from BR2-R4 |
| 3 | PC-Staff ping PC-Admin | Success (inter-VLAN routing) |
| 4 | PC-In-1 ping 172.16.20.10 | Success. `show xlate` on the ASA shows PAT to 209.165.201.2 |
| 5 | PC-Internet browse http://209.165.201.5 | DMZ web page (static NAT + ACL) |
| 6 | PC-Internet ping 192.168.1.1 or any inside host | Fails (blocked by the ASA) |
| 7 | PC-In-1 ping PC-HCM (172.16.10.x) | Success after 1–2 timeouts. `show crypto isakmp sa` on HQ-R1 shows 10.20.20.2 as QM_IDLE |
| 8 | PC-In-1 ping PC-Staff (172.16.30.x) | Success. Second SA to 10.30.30.2 |
| 9 | PC-HCM ping PC-Staff | Success through the hub. `show crypto ipsec sa` on HQ-R1 shows encaps/decaps on both peers |
| 10 | PC-HCM ping 172.16.20.10 | Success. `show ip nat translations` on BR1-R3 shows PAT to 10.20.20.2 |
| 11 | During test 7, `show ip nat translations` on BR1-R3 | No entry for 172.16.10.x → 209.165.201.x (NAT exempt) |
| 12 | PC-Internet ping 10.20.20.2 then any 172.16.10.x | Branch LAN unreachable: ISP has no route, ZBF drops |
| 13 | BR1-R3 `show policy-map type inspect zone-pair sessions` | Sessions listed for the LAN and VPN classes |
| 14 | SSH to HQ-R1 with wrong password twice | Quiet mode for 60 s (`show login`) |
| 15 | Plug a second PC into HQ-S1 F0/1 | Port security logs a violation (restrict) |
| 16 | Branch PC `nslookup` or browse by name (optional) | DMZ DNS answers via 209.165.201.5 |

## 5. Troubleshooting

- **Tunnel won't come up:** `show crypto isakmp sa`. MM_NO_STATE usually means a key or policy mismatch. Check that the crypto ACLs mirror each other. `python3 tools/validate_configs.py` checks this offline.
- **Ping works but isn't encrypted:** check the branch NAT ACL. If VPN traffic gets PAT'd, it no longer matches the crypto ACL.
- **HQ → branch fails but branch → HQ DMZ works:** check BR1's OUT-2-IN zone-pair and ACL 102.
- **ASA drops replies to inside pings:** confirm `inspect icmp` is in `global_policy`.
