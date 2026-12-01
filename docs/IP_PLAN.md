# IP Addressing and VLAN Plan

## Networks

| Network | Purpose | Site |
|---|---|---|
| 192.168.1.0/24 | HQ inside users (ASA inside) | HQ |
| 192.168.2.0/24 | HQ DMZ (ASA dmz) | HQ |
| 209.165.201.0/28 | HQ public block: HQ-R1 ↔ ASA outside, static NAT pool | HQ |
| 10.10.10.0/30 | WAN HQ-R1 ↔ ISP-R2 | WAN |
| 10.20.20.0/30 | WAN BR1-R3 ↔ ISP-R2 | WAN |
| 10.30.30.0/30 | WAN BR2-R4 ↔ ISP-R2 | WAN |
| 172.16.20.0/24 | Simulated Internet host LAN | ISP |
| 172.16.10.0/24 | Branch 1 LAN | Branch 1 |
| 172.16.30.0/24 | Branch 2 VLAN 10 STAFF | Branch 2 |
| 172.16.31.0/24 | Branch 2 VLAN 20 ADMIN | Branch 2 |

## VLANs

| VLAN | Name | Where | Purpose |
|---|---|---|---|
| 1 | default | HQ-S1, HQ-S2, BR1-S3 | HQ inside / Branch 1 users and switch management |
| 10 | STAFF | BR2-S4 | Branch 2 staff |
| 20 | ADMIN | BR2-S4 | Branch 2 admin and switch management |
| 99 | NATIVE | HQ-S1/S2 trunk, BR2-S4 trunk | Native VLAN on 802.1Q trunks (no hosts) |
| 999 | BLACKHOLE | All switches | Unused ports, shut down |

Branch 2 uses 172.16.30.0/23, so both VLANs are covered by one wildcard (`172.16.30.0 0.0.1.255`) in the crypto and NAT ACLs.

## Device interfaces

| Device | Interface | IP address | Mask | Notes |
|---|---|---|---|---|
| HQ-R1 | G0/0 | 209.165.201.1 | 255.255.255.240 | To ASA outside |
| HQ-R1 | S0/3/0 | 10.10.10.1 | 255.255.255.252 | To ISP, crypto map |
| ISP-R2 | S0/3/0 | 10.10.10.2 | 255.255.255.252 | To HQ-R1 |
| ISP-R2 | S0/3/1 | 10.20.20.1 | 255.255.255.252 | To BR1-R3 |
| ISP-R2 | G0/0 | 10.30.30.1 | 255.255.255.252 | To BR2-R4 |
| ISP-R2 | G0/1 | 172.16.20.1 | 255.255.255.0 | Internet LAN |
| HQ-ASA | G1/1 dmz | 192.168.2.1 | 255.255.255.0 | Level 50 |
| HQ-ASA | G1/2 outside | 209.165.201.2 | 255.255.255.240 | Level 0, PAT address |
| HQ-ASA | G1/3 inside | 192.168.1.1 | 255.255.255.0 | Level 100, DHCP server |
| BR1-R3 | G0/0 | 172.16.10.1 | 255.255.255.0 | LAN, IN-ZONE, NAT inside |
| BR1-R3 | S0/3/1 | 10.20.20.2 | 255.255.255.252 | WAN, OUT-ZONE, NAT outside, crypto map |
| BR2-R4 | G0/0.10 | 172.16.30.1 | 255.255.255.0 | VLAN 10 gateway |
| BR2-R4 | G0/0.20 | 172.16.31.1 | 255.255.255.0 | VLAN 20 gateway |
| BR2-R4 | G0/0.99 | — | — | Native VLAN 99 |
| BR2-R4 | G0/1 | 10.30.30.2 | 255.255.255.252 | WAN, NAT outside, crypto map |
| HQ-S1 | VLAN 1 | 192.168.1.2 | 255.255.255.0 | GW 192.168.1.1 |
| HQ-S2 | VLAN 1 | 192.168.1.3 | 255.255.255.0 | GW 192.168.1.1 |
| BR1-S3 | VLAN 1 | 172.16.10.2 | 255.255.255.0 | GW 172.16.10.1 |
| BR2-S4 | VLAN 20 | 172.16.31.2 | 255.255.255.0 | GW 172.16.31.1 |

## End hosts

| Host | Address | Gateway | Method |
|---|---|---|---|
| PC-In-1, PC-In-2 | 192.168.1.50–100 | 192.168.1.1 | DHCP (ASA) |
| DMZ server | 192.168.2.10 (public 209.165.201.5) | 192.168.2.1 | Static: HTTP, DNS, RADIUS (AAA) |
| Server 0 (DMZ) | 192.168.2.20 | 192.168.2.1 | Static |
| PC-Internet | 172.16.20.10 | 172.16.20.1 | Static |
| PC-HCM | 172.16.10.31+ | 172.16.10.1 | DHCP (BR1-R3) |
| Server1 | 172.16.10.20 | 172.16.10.1 | Static |
| PC-Staff (VLAN 10) | 172.16.30.11+ | 172.16.30.1 | DHCP (BR2-R4) |
| PC-Admin (VLAN 20) | 172.16.31.11+ | 172.16.31.1 | DHCP (BR2-R4) |

DNS for all DHCP clients is the DMZ server: 192.168.2.10 from inside HQ, 209.165.201.5 from the branches.
