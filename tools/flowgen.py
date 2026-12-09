#!/usr/bin/env python3
"""Gerador determinístico de flow (IPFIX v10 e sFlow v5) para validar o Akvorado.

Só biblioteca padrão. Cada fluxo "amostrado" enviado tem bytes/pacotes conhecidos;
o volume real reconstruído é bytes_amostrados * taxa. O resumo JSON impresso no fim
é a referência para comparar com o ClickHouse.

Exemplo:
  flowgen.py --target 192.168.1.101 --proto ipfix --rate 4096 --flows 200
"""
import argparse, json, socket, struct, time, ipaddress

PORTS = [(6, 443), (6, 80), (17, 53), (6, 22), (17, 123)]   # (protocolo, porta destino)
SIZES = [60, 576, 1500]                                      # tamanho IP do pacote
EXPORT_PORT = {"ipfix": 4739, "sflow": 6343}


def lab_flow(i):
    proto, dport = PORTS[i % len(PORTS)]
    return {
        "src": "192.0.2.%d" % (10 + i % 200),          # "customers" na config de exemplo
        "dst": "203.0.113.%d" % (10 + i % 50),         # "servers"
        "sport": 40000 + i % 20000,
        "dport": dport,
        "proto": proto,
        "size": SIZES[i % len(SIZES)],
        "pkts": 1 + i % 5,                              # pacotes amostrados no fluxo
        "src_as": 64496, "dst_as": 64511,
    }


# ---------------- IPFIX ----------------
TEMPLATE = [(8, 4), (12, 4), (7, 2), (11, 2), (4, 1), (1, 8), (2, 8), (10, 4), (14, 4),
            (152, 8), (153, 8), (34, 4), (16, 4), (17, 4), (9, 1), (13, 1), (60, 1)]
TID = 256


def ipfix_msg(domain, seq, records):
    tpl = struct.pack("!HH", TID, len(TEMPLATE)) + b"".join(struct.pack("!HH", a, b) for a, b in TEMPLATE)
    tset = struct.pack("!HH", 2, 4 + len(tpl)) + tpl
    body = b"".join(records)
    dset = struct.pack("!HH", TID, 4 + len(body)) + body
    length = 16 + len(tset) + len(dset)
    return struct.pack("!HHIII", 10, length, int(time.time()), seq, domain) + tset + dset


def ipfix_record(f, rate):
    now = int(time.time() * 1000)
    ip = lambda s: int(ipaddress.IPv4Address(s)).to_bytes(4, "big")
    octets = f["pkts"] * f["size"]
    return (ip(f["src"]) + ip(f["dst"]) + struct.pack("!HHB", f["sport"], f["dport"], f["proto"])
            + struct.pack("!QQII", octets, f["pkts"], 1, 2)
            + struct.pack("!QQ", now - 1000, now)
            + struct.pack("!IIIBBB", rate, f["src_as"], f["dst_as"], 24, 24, 4))


# ---------------- sFlow ----------------
def raw_header(f):
    eth = b"\x02\x00\x00\x00\x00\x02" + b"\x02\x00\x00\x00\x00\x01" + b"\x08\x00"
    ip = lambda s: int(ipaddress.IPv4Address(s)).to_bytes(4, "big")
    iph = struct.pack("!BBHHHBBH", 0x45, 0, f["size"], 0, 0, 64, f["proto"], 0) + ip(f["src"]) + ip(f["dst"])
    if f["proto"] == 6:
        l4 = struct.pack("!HHIIBBHHH", f["sport"], f["dport"], 0, 0, 0x50, 0x10, 1024, 0, 0)
    else:
        l4 = struct.pack("!HHHH", f["sport"], f["dport"], max(8, f["size"] - 20), 0)
    return eth + iph + l4


def sflow_sample(seq, f, rate):
    hdr = raw_header(f)
    pad = (-len(hdr)) % 4
    frame = 14 + f["size"]
    rec = struct.pack("!IIII", 1, frame, 0, len(hdr)) + hdr + b"\0" * pad   # header protocol=1 (ethernet)
    rec = struct.pack("!II", 1, len(rec)) + rec                             # registro "raw packet header"
    body = struct.pack("!IIIIIIII", seq, 1, rate, seq * rate, 0, 1, 2, 1) + rec
    return struct.pack("!II", 1, len(body)) + body


def sflow_datagram(agent, seq, samples):
    h = struct.pack("!IIIIIII", 5, 1, int(ipaddress.IPv4Address(agent)), 0, seq, int(time.time()) & 0xFFFFFFFF, len(samples))
    return h + b"".join(samples)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--target", required=True)
    p.add_argument("--proto", choices=EXPORT_PORT, required=True)
    p.add_argument("--rate", type=int, required=True, help="taxa de amostragem 1:N")
    p.add_argument("--flows", type=int, default=200)
    p.add_argument("--agent", default="192.168.1.230", help="IP do agente (sFlow)")
    p.add_argument("--flush", type=float, default=6.0, help="segundos até o fluxo batimento (0 desliga)")
    p.add_argument("--domain", type=int, default=1)
    a = p.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    dest = (a.target, EXPORT_PORT[a.proto])
    t0 = int(time.time() * 1000)
    flows = [lab_flow(i) for i in range(a.flows)]
    if a.proto == "sflow":   # sFlow: cada amostra é 1 pacote; um "fluxo" de N pacotes vira N amostras
        flows = [dict(f, pkts=1) for f in flows for _ in range(f["pkts"])]
    per_msg = 15 if a.proto == "ipfix" else 5
    seq = 0
    for i in range(0, len(flows), per_msg):
        chunk = flows[i:i + per_msg]
        if a.proto == "ipfix":
            msg = ipfix_msg(a.domain, seq, [ipfix_record(f, a.rate) for f in chunk])
        else:
            msg = sflow_datagram(a.agent, seq, [sflow_sample(seq + k + 1, f, a.rate) for k, f in enumerate(chunk)])
        sock.sendto(msg, dest)
        seq += len(chunk)
        time.sleep(0.01)
    t1 = int(time.time() * 1000)
    if a.flush:
        # O outlet do Akvorado só avalia o tempo máximo de lote (5 s) quando chega um novo fluxo.
        # Com tráfego esparso (laboratório) as últimas linhas ficam retidas; um fluxo "batimento"
        # (taxa 1, origem 198.51.100.254, fora das contas) libera o lote.
        time.sleep(a.flush)
        hb = dict(lab_flow(0), src="198.51.100.254", pkts=1)
        msg = (ipfix_msg(a.domain, seq, [ipfix_record(hb, 1)]) if a.proto == "ipfix"
               else sflow_datagram(a.agent, seq, [sflow_sample(seq + 1, hb, 1)]))
        sock.sendto(msg, dest)

    pk = sum(f["pkts"] for f in flows)
    by = sum(f["pkts"] * f["size"] for f in flows)
    print(json.dumps({
        "proto": a.proto, "rate": a.rate, "flows": len(flows), "t_start_ms": t0, "t_end_ms": t1,
        "packets_sampled": pk, "bytes_sampled": by,
        "packets_reconstructed": pk * a.rate, "bytes_reconstructed": by * a.rate,
    }))


if __name__ == "__main__":
    main()
