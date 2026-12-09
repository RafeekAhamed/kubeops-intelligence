from fastapi import APIRouter, HTTPException
from kubernetes.client.exceptions import ApiException
from app.kubernetes.client import apps_v1

from app.kubernetes.client import v1

router = APIRouter(
    prefix="/api/kubernetes",
    tags=["Kubernetes"]
)


@router.get("/nodes")
def get_nodes():
    try:
        nodes = v1.list_node()

        result = []

        for node in nodes.items:
            labels = node.metadata.labels or {}

            roles = [
                label.split("/", 1)[1]
                for label in labels
                if label.startswith("node-role.kubernetes.io/")
            ]

            if not roles:
                roles = [labels.get("kubernetes.io/role", "worker")]

            ready_status = next(
                (
                    condition.status
                    for condition in (node.status.conditions or [])
                    if condition.type == "Ready"
                ),
                "Unknown"
            )

            result.append({
                "name": node.metadata.name,
                "status": ready_status,
                "roles": roles,
                "internal_ip": next(
                    (
                        address.address
                        for address in node.status.addresses or []
                        if address.type == "InternalIP"
                    ),
                    None
                ),
                "kubernetes_version": node.status.node_info.kubelet_version
            })

        return result

    except ApiException as error:
        raise HTTPException(
            status_code=error.status or 500,
            detail=error.reason
        )


@router.get("/pods")
def get_pods(namespace: str = "default"):
    try:
        pods = v1.list_namespaced_pod(namespace=namespace)

        return [
            {
                "name": pod.metadata.name,
                "namespace": pod.metadata.namespace,
                "status": pod.status.phase,
                "node": pod.spec.node_name,
                "restarts": sum(
                    container.restart_count
                    for container in (pod.status.container_statuses or [])
                )
            }
            for pod in pods.items
        ]

    except ApiException as error:
        raise HTTPException(
            status_code=error.status or 500,
            detail=error.reason
        )


@router.get("/namespaces")
def get_namespaces():
    try:
        namespaces = v1.list_namespace()

        return [
            namespace.metadata.name
            for namespace in namespaces.items
        ]

    except ApiException as error:
        raise HTTPException(
            status_code=error.status or 500,
            detail=error.reason
        )


@router.get("/deployments")
def get_deployments(namespace: str = "default"):

    try:
        deployments = apps_v1.list_namespaced_deployment(
            namespace=namespace
        )

        result = []

        for deployment in deployments.items:

            status = deployment.status
            spec = deployment.spec

            desired = spec.replicas or 0
            ready = status.ready_replicas or 0
            available = status.available_replicas or 0
            updated = status.updated_replicas or 0

            health = (
                "Healthy"
                if available >= desired and ready >= desired
                else "Degraded"
            )

            result.append({
                "name": deployment.metadata.name,
                "namespace": deployment.metadata.namespace,
                "desired_replicas": desired,
                "ready_replicas": ready,
                "available_replicas": available,
                "updated_replicas": updated,
                "health": health
            })

        return result

    except ApiException as error:
        raise HTTPException(
            status_code=error.status or 500,
            detail=error.reason
        )