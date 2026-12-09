def analyze_event(event):

    reason = event.reason or "Unknown"
    message = event.message or "No event message available."

    event_type = event.type or "Normal"

    involved_object = event.involved_object

    resource_name = (
        involved_object.name
        if involved_object
        else "Unknown"
    )

    resource_kind = (
        involved_object.kind
        if involved_object
        else "Unknown"
    )

    namespace = event.metadata.namespace

    message_lower = message.lower()

    failure_type = None
    severity = "Warning"
    recommendation = "Inspect the Kubernetes event and resource status."

    # 1. Missing Secret detection
    if "secret" in message_lower and "not found" in message_lower:

        failure_type = "MissingSecret"
        severity = "High"

        recommendation = (
            "Verify that the referenced Secret exists in the same namespace. "
            "Check the Secret name and required keys."
        )

    # 2. Image pull failure detection
    elif (
        "failed to pull image" in message_lower
        or "errimagepull" in message_lower
        or "imagepullbackoff" in message_lower
        or "back-off pulling image" in message_lower
    ):

        failure_type = "ImagePullFailure"
        severity = "High"

        recommendation = (
            "Verify the container image name and tag, registry availability, "
            "network connectivity and image pull credentials."
        )

    # 3. Scheduling failure
    elif reason == "FailedScheduling":

        failure_type = "FailedScheduling"
        severity = "High"

        recommendation = (
            "Inspect node capacity, resource requests, node selectors, "
            "taints and tolerations."
        )

    # 4. Volume mount failure
    elif reason in ["FailedMount", "FailedAttachVolume"]:

        failure_type = reason
        severity = "High"

        recommendation = (
            "Verify PersistentVolumeClaims, volume definitions, "
            "mount paths and storage availability."
        )

    # 5. Container restart backoff
    elif reason == "BackOff":

        failure_type = "ContainerBackOff"
        severity = "High"

        recommendation = (
            "Inspect container logs, previous termination reasons "
            "and application startup configuration."
        )

    # 6. Health probe failure
    elif reason == "Unhealthy":

        failure_type = "Unhealthy"
        severity = "Warning"

        recommendation = (
            "Inspect liveness and readiness probe configuration, "
            "application health endpoints and container logs."
        )

    # 7. Generic Kubernetes failure
    elif reason == "Failed":

        failure_type = "KubernetesFailure"
        severity = "High"

        recommendation = (
            "Inspect the event message and referenced Kubernetes "
            "resources to identify the failure."
        )

    # Ignore events that do not indicate a recognized problem
    if failure_type is None:
        return None

    return {
        "namespace": namespace,
        "resource_name": resource_name,
        "resource_kind": resource_kind,
        "failure_type": failure_type,
        "event_type": event_type,
        "reason": reason,
        "severity": severity,
        "message": message,
        "recommendation": recommendation,
        "count": event.count or 1,
        "last_timestamp": (
            event.last_timestamp.isoformat()
            if event.last_timestamp
            else None
        )
    }