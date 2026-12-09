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

## Pendente na fase 2
Painel no Grafana (Grafana ainda não implantado).
