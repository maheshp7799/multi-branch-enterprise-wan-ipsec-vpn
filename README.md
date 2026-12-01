# Multi-Branch Enterprise WAN with NAT and Site-to-Site IPsec VPN

A Cisco Packet Tracer design that connects a **headquarters** and **two remote branch offices** over a simulated ISP. All inter-site traffic travels through **AES-256 IPsec tunnels** (hub-and-spoke). **Static NAT** publishes a DMZ server. **PAT** gives every site Internet access. The perimeter is protected by a **Cisco ASA** at HQ and an **IOS Zone-Based Firewall** at Branch 1.

```mermaid
flowchart LR
  subgraph HQ["HQ"]
    direction TB
    PCIN["PC-In-1 / PC-In-2<br/>192.168.1.0/24"] --- S1S2["HQ-S1 / HQ-S2"]
    S1S2 --- ASA["HQ-ASA 5506-X<br/>inside 100 / dmz 50 / outside 0"]
    DMZ["DMZ server 192.168.2.10<br/>static NAT 209.165.201.5"] --- ASA
    ASA ---|209.165.201.0/28| R1["HQ-R1<br/>VPN hub"]
  end
  R1 ===|10.10.10.0/30| ISP["ISP-R2"]
  ISP --- NET["Internet PC<br/>172.16.20.0/24"]
  ISP ===|10.20.20.0/30| R3["BR1-R3<br/>ZBF + PAT + DHCP"]
  ISP ===|10.30.30.0/30| R4["BR2-R4<br/>Router-on-a-stick + PAT + DHCP"]
  subgraph B1["Branch 1 (HCM)"]
    R3 --- S3["BR1-S3"] --- L1["PC-HCM, Server1<br/>172.16.10.0/24"]
  end
  subgraph B2["Branch 2"]
    R4 --- S4["BR2-S4"] --- L2["VLAN 10 STAFF 172.16.30.0/24<br/>VLAN 20 ADMIN 172.16.31.0/24"]
  end
  R1 -. "IPsec tunnel 1" .- R3
  R1 -. "IPsec tunnel 2" .- R4
```

## Features

| Area | What's configured | Where |
|---|---|---|
| **Site-to-site IPsec VPN** | Hub-and-spoke. IKE: AES-256, SHA, DH group 5, PSK. IPsec: ESP-AES-256/SHA-HMAC, PFS. One crypto map with two entries on the hub. Branch-to-branch traffic hairpins through the hub. | HQ-R1, BR1-R3, BR2-R4 |
| **Static NAT** | DMZ server 192.168.2.10 ↔ 209.165.201.5 | HQ-ASA |
| **PAT (NAT overload)** | HQ inside → ASA outside IP. Each branch LAN → its WAN IP. | HQ-ASA, BR1-R3, BR2-R4 |
| **NAT exemption** | Branch NAT ACLs deny VPN flows, so tunnel traffic keeps its real addresses | BR1-R3, BR2-R4 |
| **Perimeter firewall** | Security levels inside 100 / dmz 50 / outside 0. Outside ACL allows only HTTP/HTTPS/DNS/ICMP to the DMZ server and RADIUS from HQ-R1. MPF ICMP inspection. | HQ-ASA |
| **Zone-Based Firewall** | IN-ZONE/OUT-ZONE. LAN-initiated traffic is inspected. From outside, only decrypted VPN traffic may start sessions. | BR1-R3 |
| **Routing** | OSPF area 0 (HQ-R1 ↔ ASA, default originated by R1). Static and default routes at the ISP and branches. | All routers |
| **VLANs and inter-VLAN routing** | STAFF (10), ADMIN (20), native 99. Router-on-a-stick with 802.1Q subinterfaces. | BR2-R4, BR2-S4 |
| **DHCP** | ASA for HQ inside. Router pools for Branch 1 and each Branch 2 VLAN. | HQ-ASA, BR1-R3, BR2-R4 |
| **Device hardening** | SSHv2 only on all VTY lines (0–15), local/RADIUS AAA, `login block-for`, encrypted passwords, MOTD banners, exec timeouts | All devices |
| **Layer 2 security** | Port security (sticky, max 2, restrict), PortFast + BPDU Guard, native VLAN 99, DTP off, unused ports shut and parked in BLACKHOLE VLAN 999 | All switches |

## How traffic flows

| Flow | Path |
|---|---|
| HQ user → Internet | ASA PAT to 209.165.201.2 → HQ-R1 → ISP |
| Internet → HQ web server | 209.165.201.5 → ASA static NAT → ACL allows 80/443 → 192.168.2.10 |
| HQ user → Branch 1/2 | ASA PAT to 209.165.201.2 → HQ-R1 encrypts (crypto map entry 10/20) → spoke decrypts → (BR1 ZBF admits VPN traffic) → LAN |
| Branch → Internet | Spoke PAT to its WAN IP. VPN destinations are excluded from NAT. |
| Branch → HQ DMZ server | Encrypted to HQ-R1 → ASA → 209.165.201.5 |
| Branch 1 ↔ Branch 2 | Tunnel to HQ-R1 → decrypted → re-encrypted into the other tunnel |

HQ users are PAT'd by the ASA before reaching HQ-R1, so the tunnels protect HQ's public /28 (209.165.201.0/28) instead of 192.168.1.0/24. This works on Packet Tracer's ASA and keeps HQ's inside addresses hidden from the branches. Branches can reach the DMZ server, but they can't start connections to HQ inside hosts. See [docs/DESIGN_NOTES.md](docs/DESIGN_NOTES.md).

## Repository layout

```
configs/                 One ready-to-paste CLI script per device
  HQ-R1.txt  ISP-R2.txt  BR1-R3.txt  BR2-R4.txt  HQ-ASA.txt
  HQ-S1.txt  HQ-S2.txt   BR1-S3.txt  BR2-S4.txt
docs/IP_PLAN.md          Full addressing and VLAN plan
docs/BUILD_GUIDE.md      Devices, cabling, build order, verification checklist
docs/DESIGN_NOTES.md     Design decisions and the projects this was built from
tools/validate_configs.py  Offline consistency checks (subnets, VPN mirroring, NAT exemption, ZBF, VTY and unused-port hardening)
```

## Quick start

1. This repository has the device configs, not a `.pkt` file. Build the topology in Packet Tracer 8.x using the device and cabling tables in [docs/BUILD_GUIDE.md](docs/BUILD_GUIDE.md).
2. Paste each file from `configs/` into its device. On HQ-R1, BR1-R3 and BR2-R4, reload after enabling the `securityk9` license, then paste the rest.
3. Set the PCs to DHCP and the servers to their static addresses (see [docs/IP_PLAN.md](docs/IP_PLAN.md)).
4. Run the verification checklist in the build guide.
5. Optional: `python3 tools/validate_configs.py` re-checks the configs after you edit them.

## Key verification commands

```
show crypto isakmp sa                 ! QM_IDLE = phase 1 up (HQ-R1 shows two peers)
show crypto ipsec sa                  ! #pkts encaps/decaps increasing
show ip nat translations              ! branch PAT entries, no entries for VPN traffic
show policy-map type inspect zone-pair sessions   ! BR1 ZBF sessions
show xlate / show nat / show conn     ! ASA translations and connections
show ip ospf neighbor / show ip route
```

## Credits

This lab combines and extends two earlier Packet Tracer projects. See [docs/DESIGN_NOTES.md](docs/DESIGN_NOTES.md#credits) and [LICENSE](LICENSE).

> All passwords and pre-shared keys are lab-only values. Don't reuse them on real equipment.
