# Limitações do laboratório

- **CPU do master:** o nó já tem 100% de CPU *reservada* por outras cargas; os pods do master (Kafka, ClickHouse, outlet) rodam sem `requests` de CPU (Burstable).
- **Lote do outlet com tráfego esparso:** o outlet só avalia o tempo máximo de lote (5 s) quando chega um novo fluxo. Com pouco tráfego, as últimas linhas ficam retidas até o próximo fluxo (`outlet/clickhouse/worker.go`). O `flowgen.py` envia um fluxo "batimento" (taxa 1, origem `198.51.100.254`) para liberar o lote. Em produção, com tráfego contínuo, não aparece.
- **GeoIP desligado:** sem base GeoIP o ASN vem só do próprio flow (IPFIX). O watcher inotify do GeoIP falhava no master (`too many open files`).
- **Perda de UDP:** exportadores UDP não têm retransmissão; durante queda do inlet o flow é perdido.
- **Um único exportador de teste** (o Pi, `192.168.1.230`): painéis por exportador só ganham sentido nas fases 3 e 4.
