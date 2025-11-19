#!/usr/bin/env python3
import socket
import uuid
import time
import xml.etree.ElementTree as ET

MULTICAST_ADDR = "239.255.255.250"
PORT = 3702

# WS-Discovery Probe message for ONVIF devices
def build_probe_message():
    message_id = f"uuid:{uuid.uuid4()}"
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope"
            xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing"
            xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"
            xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
  <e:Header>
    <w:MessageID>{message_id}</w:MessageID>
    <w:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>
    <w:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action>
  </e:Header>
  <e:Body>
    <d:Probe>
      <d:Types>dn:NetworkVideoTransmitter</d:Types>
    </d:Probe>
  </e:Body>
</e:Envelope>"""
    return xml.encode("utf-8")


def discover_onvif(timeout=3.0):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    sock.settimeout(timeout)

    probe = build_probe_message()
    print(f"[*] Sending WS-Discovery probe to {MULTICAST_ADDR}:{PORT} ...")
    sock.sendto(probe, (MULTICAST_ADDR, PORT))

    start = time.time()
    devices = []

    while True:
        try:
            data, addr = sock.recvfrom(65535)
        except socket.timeout:
            break

        ip = addr[0]
        # Try to parse XML and extract XAddrs / scopes
        try:
            root = ET.fromstring(data)
            ns = {
                "s": "http://www.w3.org/2003/05/soap-envelope",
                "a": "http://schemas.xmlsoap.org/ws/2004/08/addressing",
                "d": "http://schemas.xmlsoap.org/ws/2005/04/discovery",
            }

            xaddrs = []
            scopes = []

            for match in root.findall(".//d:ProbeMatch", ns):
                xa = match.find("d:XAddrs", ns)
                sc = match.find("d:Scopes", ns)
                if xa is not None and xa.text:
                    xaddrs.extend(xa.text.split())
                if sc is not None and sc.text:
                    scopes.extend(sc.text.split())

            devices.append({
                "ip": ip,
                "xaddrs": xaddrs,
                "scopes": scopes,
            })

        except Exception as e:
            print(f"[!] Failed to parse response from {ip}: {e}")
            continue

        if time.time() - start > timeout:
            break

    sock.close()
    return devices


if __name__ == "__main__":
    devices = discover_onvif(timeout=5.0)

    if not devices:
        print("[-] No ONVIF devices found.")
    else:
        print(f"[+] Found {len(devices)} ONVIF device(s):\n")
        for i, dev in enumerate(devices, 1):
            print(f"Device #{i}")
            print(f"  IP: {dev['ip']}")
            if dev["xaddrs"]:
                print("  XAddrs:")
                for x in dev["xaddrs"]:
                    print(f"    {x}")
            if dev["scopes"]:
                print("  Scopes:")
                for s in dev["scopes"]:
                    print(f"    {s}")
            print()
