# Resultados

## Fase 1 (plataforma)
ArgoCD `Synced/Healthy` (root, metallb, metallb-config, flow-lab); 7 pods `Running`; ClickHouse 26.8 e Kafka (tópico `flows-v5`) ok; coletor em `192.168.1.101` (MetalLB L2) preserva o IP de origem do exportador (testado com UDP do Pi).

## Fase 2 (validação sintética)
Gerador: `tools/flowgen.py` (IPFIX v10 e sFlow v5, stdlib), escolhido por ser determinístico: o total reconstruído esperado é conhecido. Verificação: `tools/verify_fase2.py docs/fase2-execucoes.jsonl`.

| Protocolo | Taxa | Linhas | Pacotes reconstruídos | Bytes reconstruídos | Resultado |
|---|---|---|---|---|---|
| IPFIX | 1:1000 | 200 | 600 000 | 425 352 000 | OK (exato) |
| IPFIX | 1:4096 | 200 | 2 457 600 | 1 742 241 792 | OK (exato) |
| IPFIX | 1:8192 | 200 | 4 915 200 | 3 484 483 584 | OK (exato) |
| sFlow | 1:1000 | 600 | 600 000 | 425 352 000 | OK (exato) |
| sFlow | 1:4096 | 600 | 2 457 600 | 1 742 241 792 | OK (exato) |
| sFlow | 1:8192 | 600 | 4 915 200 | 3 484 483 584 | OK (exato) |

- O volume reconstruído é `sum(Bytes * SamplingRate)`; a coluna `Bytes` guarda o valor amostrado. Consultas devem multiplicar pela taxa.
- Campos conferidos em uma linha: exportador (`::ffff:192.168.1.230`, nome `lab-gerador`), interfaces estáticas (`eth-externa` external, `eth-interna` internal), IPs, portas, protocolo, SrcAS/DstAS (via IPFIX), prefixo e máscara, rede (`ipv4-customers`/`ipv4-servers`).
- **Teste de falha (UDP):** inlet parado, 100 fluxos enviados: 0 linhas (UDP não é retido; a perda é a janela de queda). Após a volta: 100 de 100.
- **Teste de falha (Kafka):** outlet parado, 100 fluxos enviados: 0 linhas durante a queda; ao voltar, 100 de 100 (o Kafka reteve sem perda).

## Painel Grafana (aceite da fase 2)
Dashboard `Flow Lab` (Grafana 13.3-slim, plugin ClickHouse 4.25.0), provisionado por ConfigMap: totais, tráfego por exportador (bits/s), top origens e destinos, protocolo/porta, exportador/interface/taxa, ASN/prefixo e sentido.

Conferência: 3 execuções novas (IPFIX 1:1000, IPFIX 1:4096, sFlow 1:8192, 200 fluxos cada) e as consultas dos próprios painéis executadas pela API do Grafana (`/api/ds/query`):

| Painel | Esperado | Grafana |
|---|---|---|
| Bytes reconstruídos | 5 652 077 556 | 5 652 077 556 |
| Pacotes reconstruídos | 7 972 803 | 7 972 803 |
| Registros | 1 003 (1 000 + 3 batimentos) | 1 003 |
| Exportadores | 1 | 1 |
| Bytes por taxa 1000 / 4096 / 8192 | 425 352 000 / 1 742 241 792 / 3 484 483 584 | idem |

Observação: o sFlow não traz ASN (sem extended gateway nem GeoIP), então esses bytes aparecem com ASN 0; o ASN 64496 vem do IPFIX.
