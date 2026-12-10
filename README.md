# Binario-Cloud: laboratório de flow (Akvorado + ClickHouse + Kafka)

Laboratório GitOps (ArgoCD) para validar monitoramento de tráfego por flow. **Repositório público: sem segredos e sem dados de produção.**

## Estrutura
- `clusters/lab/`: app-of-apps (`root.yaml` + `apps/`)
- `apps/metallb/`: MetalLB L2 (pool de laboratório) · `apps/flow-lab/`: Kafka, Valkey, ClickHouse, Akvorado, coletor
- `tools/`, `docs/`: scripts e resultados (fases seguintes)

## Versões fixadas
| Componente | Versão | Imagem amd64 |
|---|---|---|
| Akvorado | 2026.12.0 | ghcr.io/akvorado/akvorado (multi-arch) |
| ClickHouse | 26.8 | clickhouse/clickhouse-server |
| Kafka (KRaft, 1 broker) | 4.3.2 | apache/kafka |
| Valkey (Redis) | 9.1 | valkey/valkey |
| MetalLB | v0.16.2 | manifesto nativo |

Manifestos derivados do `docker/docker-compose.yml` e `config/` do release Akvorado v2026.12.0 (AGPL-3.0); sem Traefik (acesso por port-forward) e sem operadores.

## Bootstrap (único `kubectl apply` manual)
    kubectl --context kubeadm-master apply -f clusters/lab/root.yaml
Depois, sincronize `metallb`, `metallb-config` e `flow-lab` no ArgoCD. A sincronização automática (prune/selfHeal) só entra após o primeiro ciclo validado.

## Acesso
    kubectl --context kubeadm-master -n flow-lab port-forward svc/akvorado-console 8080:8080

## Coletor
IP fixo `192.168.1.101` (MetalLB L2), UDP 2055 (NetFlow), 4739 (IPFIX), 6343 (sFlow), `externalTrafficPolicy: Local` para preservar o IP de origem.

## Grafana
Segredo do admin fora do Git (exceção documentada ao "tudo por GitOps"):

    kubectl --context kubeadm-master -n flow-lab create secret generic grafana-admin --from-literal=password="$(openssl rand -base64 18 | tr -d '/+=')"
    kubectl --context kubeadm-master -n flow-lab get secret grafana-admin -o jsonpath='{.data.password}' | base64 -d; echo
    kubectl --context kubeadm-master -n flow-lab port-forward svc/grafana 3000:3000   # usuário: admin
Plugin `grafana-clickhouse-datasource` 4.25.0 (instalado na partida; o cluster precisa de saída para grafana.com).

## Acesso por Ingress (ingress-nginx NodePort)

DNS: `akvorado.jaco.lab` e `flow-grafana.jaco.lab` → IP de um nó (ex.: 192.168.1.241).

- Console: `http://akvorado.jaco.lab:30922`
- Grafana: `http://flow-grafana.jaco.lab:30922`
