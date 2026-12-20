# TechShop: microservices deployment and monitoring lab

A small shop made of three Flask services and a PostgreSQL database, delivered with Jenkins, Docker, Kubernetes (Minikube), Prometheus and Grafana.

| Path | What it holds |
|---|---|
| `services/frontend` | Web UI, calls the other two services |
| `services/product-service` | Catalogue and stock, stored in PostgreSQL |
| `services/order-service` | Orders, reserves stock through the product service |
| `tests/functional` | Selenium WebDriver tests |
| `k8s/` | Deployments, Services, PV, PVC, HPA |
| `monitoring/` | Prometheus, kube-state-metrics, Grafana and dashboards |
| `loadtest/` | Locust workload |
| `Jenkinsfile` | The CI/CD pipeline |

All passwords in this repository are throwaway values for a local lab cluster.
