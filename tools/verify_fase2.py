#!/usr/bin/env python3
"""Compara o resumo do flowgen (JSON lines) com o que o ClickHouse armazenou.

Uso: verify_fase2.py runs.jsonl   (usa kubectl exec no clickhouse-0; contexto via $KUBE_CONTEXT)
"""
import json, os, subprocess, sys

CTX = os.environ.get("KUBE_CONTEXT", "kubeadm-master")


def ch(q):
    out = subprocess.run(["kubectl", "--context", CTX, "-n", "flow-lab", "exec", "clickhouse-0", "--",
                          "clickhouse-client", "-q", q], capture_output=True, text=True, check=True).stdout
    return out.strip().split("\t")


ok = True
print("%-6s %-5s %6s %12s %12s %14s %14s  %s" % ("proto", "taxa", "fluxos", "pkts_esp", "pkts_ch", "bytes_esp", "bytes_ch", "resultado"))
for line in open(sys.argv[1]):
    r = json.loads(line)
    lo, hi = r["t_start_ms"] // 1000 - 1, r["t_end_ms"] // 1000 + 10
    n, pk, by, rate = ch(f"select count(), sum(Packets*SamplingRate), sum(Bytes*SamplingRate), any(SamplingRate) "
                         f"from flows where toUnixTimestamp(TimeReceived) between {lo} and {hi} and SamplingRate={r['rate']}")
    n, pk, by = int(n), int(pk or 0), int(by or 0)
    good = n == r["flows"] and pk == r["packets_reconstructed"] and by == r["bytes_reconstructed"]
    ok &= good
    print("%-6s %-5d %6d %12d %12d %14d %14d  %s" % (r["proto"], r["rate"], n, r["packets_reconstructed"], pk,
                                                    r["bytes_reconstructed"], by, "OK" if good else "DIVERGE"))
sys.exit(0 if ok else 1)
