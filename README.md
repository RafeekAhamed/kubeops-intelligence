# KubeOps Intelligence



### Kubernetes Production Operations & Intelligent Troubleshooting Platform



A Kubernetes operations and troubleshooting platform designed to monitor cluster resources, identify workload failures, analyze Kubernetes events, maintain incident history, and visualize operational health through a web dashboard.



**Developer:** Rafeek Ahamed M.



**GitHub:** https://github.com/RafeekAhamed



**Repository:** https://github.com/RafeekAhamed/kubeops-intelligence



\---



## Overview



KubeOps Intelligence brings Kubernetes monitoring and troubleshooting capabilities together in a centralized dashboard.



The platform integrates a FastAPI backend with the Kubernetes Python client and PostgreSQL to collect cluster information, analyze workload failures, and maintain incident records.



A React and TypeScript frontend presents operational information through a centralized dashboard.



The project focuses on practical Kubernetes administration, incident management, troubleshooting automation, and cloud-native operations.



## Key Features



### Kubernetes Monitoring

\- Retrieve Kubernetes node information.

\- Monitor pods across namespaces.

\- Inspect deployment status.

\- Retrieve namespace information.

\- Identify unhealthy workloads.



### Intelligent Troubleshooting

\- Analyze Kubernetes warning events.

\- Identify workload configuration failures.

\- Detect missing Kubernetes Secrets.

\- Generate troubleshooting recommendations.

\- Group related failures into incident records.



### Incident Management

\- Persist incidents in PostgreSQL.

\- Track active and recovered incidents.

\- Maintain incident occurrence history.

\- Search and filter incident records.

\- View incident details and timelines.

\- Export incident records as CSV.



### Operational Analytics

\- Incident summaries.

\- Failure-type analytics.

\- Recovery analytics.

\- Incident trends.

\- Dashboard-level operational metrics.



### Web Dashboard

\- React and TypeScript interface.

\- Kubernetes resource visibility.

\- Incident monitoring.

\- Recent Kubernetes events.

\- Workload health indicators.

\- Automatic data refresh.



## Technology Stack



| Component | Technologies |

|---|---|

| Backend | Python, FastAPI |

| Frontend | React, TypeScript |

| Build Tool | Vite |

| Database | PostgreSQL |

| ORM | SQLAlchemy |

| Kubernetes Integration | Kubernetes Python Client |

| Monitoring Integration | Prometheus API Client |

| API Documentation | Swagger UI, OpenAPI |

| Version Control | Git, GitHub |



## Architecture



```text

&#x20;            Kubernetes Cluster

&#x20;                    |

&#x20;                    |

&#x20;         Kubernetes Python Client

&#x20;                    |

&#x20;                    v

&#x20;             FastAPI Backend

&#x20;                    |

&#x20;         +----------+----------+

&#x20;         |                     |

&#x20;         v                     v

&#x20;  Troubleshooting         Kubernetes

&#x20;     Engine               Operations

&#x20;         |

&#x20;         v

&#x20;     PostgreSQL

&#x20;         |

&#x20;         v

&#x20;     REST APIs

&#x20;         |

&#x20;         v

&#x20;     React Dashboard

&#x20;         |

&#x20;         v

&#x20;    Operational UI

```



## Project Structure



```text

kubeops-intelligence/

|

|-- backend/

|   |-- app/

|   |   |-- core/

|   |   |-- database/

|   |   |-- kubernetes/

|   |   |-- troubleshooting/

|   |   |-- main.py

|   |

|   |-- requirements.txt

|   |-- .env.example

|

|-- frontend/

|   |-- src/

|   |-- public/

|   |-- package.json

|   |

|-- kubernetes/

|   |-- deployments/

|

|-- monitoring/

|-- database/

|-- docs/

|-- scripts/

|-- .gitignore

```



## Local Development Setup



### Prerequisites



\- Python 3.11 or later.

\- Node.js and npm.

\- PostgreSQL 17 or compatible version.

\- Docker Desktop.

\- Kubernetes cluster.

\- kubectl.

\- Git.



### 1. Clone the Repository



```bash

git clone https://github.com/RafeekAhamed/kubeops-intelligence.git



cd kubeops-intelligence

```



### 2. Configure the Backend



```powershell

cd backend



python -m venv venv



.\\venv\\Scripts\\Activate.ps1



python -m pip install -r requirements.txt

```



Create your local environment file:



```powershell

Copy-Item .env.example .env

```



Update the database configuration in `.env` with your local PostgreSQL credentials.



Never commit `.env` or expose database passwords.



### 3. Start the Backend



```powershell

python -m uvicorn app.main:app --reload

```



Backend:



`http://127.0.0.1:8000`



Swagger API documentation:



`http://127.0.0.1:8000/docs`



Health endpoint:



`http://127.0.0.1:8000/health`



### 4. Configure the Frontend



Open another terminal:



```powershell

cd frontend



npm install



npm run dev

```



Frontend:



`http://127.0.0.1:5173`



### 5. Kubernetes Connectivity



Ensure your Kubernetes cluster is running and your local kubeconfig is configured.



Verify connectivity:



```powershell

kubectl cluster-info



kubectl get nodes



kubectl get pods -A

```



The backend uses the Kubernetes Python client to communicate with the configured cluster.



## API Reference



### Kubernetes Operations



| Method | Endpoint |

|---|---|

| GET | `/api/kubernetes/nodes` |

| GET | `/api/kubernetes/pods` |

| GET | `/api/kubernetes/namespaces` |

| GET | `/api/kubernetes/deployments` |



### Troubleshooting



| Method | Endpoint |

|---|---|

| GET | `/api/troubleshooting/incidents` |

| GET | `/api/troubleshooting/events` |

| GET | `/api/troubleshooting/history` |

| GET | `/api/troubleshooting/summary` |

| GET | `/api/troubleshooting/incidents/search` |

| GET | `/api/troubleshooting/incidents/{incident\_id}` |

| GET | `/api/troubleshooting/incidents/{incident\_id}/timeline` |



### Analytics



| Method | Endpoint |

|---|---|

| GET | `/api/troubleshooting/analytics/recovery` |

| GET | `/api/troubleshooting/analytics/failures` |

| GET | `/api/troubleshooting/analytics/trends` |

| GET | `/api/troubleshooting/analytics/dashboard` |



### Incident Export



| Method | Endpoint |

|---|---|

| GET | `/api/troubleshooting/incidents/export` |



## Validation



Backend Python compilation:



```powershell

python -m compileall -q .\\app

```



Frontend TypeScript validation:



```powershell

cd frontend



npx tsc -b --pretty false

```



Explore the API using Swagger UI at `/docs`.



## Project Goals



This project demonstrates practical knowledge of:



\- Kubernetes resource management.

\- Container orchestration.

\- Python backend development.

\- REST API development.

\- PostgreSQL integration.

\- Incident detection and troubleshooting.

\- Monitoring and operational analytics.

\- React dashboard development.

\- Git and GitHub workflows.



## Current Development Status



KubeOps Intelligence is an actively developed portfolio project.



The backend, frontend dashboard, Kubernetes integration, incident management APIs, and GitHub repository have been established.



Additional improvements and validation are ongoing.



\---



**Built by Rafeek Ahamed M.**



GitHub: https://github.com/RafeekAhamed
