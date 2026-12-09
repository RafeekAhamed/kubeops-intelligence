def analyze_pod(pod):

    incidents = []

    pod_name = pod.metadata.name
    namespace = pod.metadata.namespace

    # Check container states first for specific failure reasons
    container_statuses = pod.status.container_statuses or []

    for container in container_statuses:

        state = container.state
        waiting = state.waiting if state else None
        terminated = state.terminated if state else None

        last_state = container.last_state
        last_terminated = last_state.terminated if last_state else None

        # Waiting container states
        if waiting:

            reason = waiting.reason or "Unknown"

            if reason == "CrashLoopBackOff":
                incidents.append({
                    "pod": pod_name,
                    "namespace": namespace,
                    "container": container.name,
                    "failure_type": "CrashLoopBackOff",
                    "severity": "Critical",
                    "reason": waiting.message or "Container repeatedly crashes.",
                    "recommendation": (
                        "Inspect previous container logs and "
                        "application startup configuration."
                    )
                })

            elif reason == "CreateContainerConfigError":
                incidents.append({
                    "pod": pod_name,
                    "namespace": namespace,
                    "container": container.name,
                    "failure_type": "CreateContainerConfigError",
                    "severity": "High",
                    "reason": waiting.message or "Container configuration could not be created.",
                    "recommendation": (
                        "Inspect referenced ConfigMaps and Secrets. "
                        "Verify that required resources exist in the same namespace."
                    )
                })

            elif reason in ["ImagePullBackOff", "ErrImagePull"]:
                incidents.append({
                    "pod": pod_name,
                    "namespace": namespace,
                    "container": container.name,
                    "failure_type": reason,
                    "severity": "High",
                    "reason": waiting.message or "Container image could not be pulled.",
                    "recommendation": (
                        "Verify the image name, tag, registry access "
                        "and image pull secrets."
                    )
                })

        # Detect current or previous OOMKilled termination
        current_oom = terminated and terminated.reason == "OOMKilled"
        previous_oom = last_terminated and last_terminated.reason == "OOMKilled"

        if current_oom or previous_oom:
            incidents.append({
                "pod": pod_name,
                "namespace": namespace,
                "container": container.name,
                "failure_type": "OOMKilled",
                "severity": "Critical",
                "reason": (
                    "Container was terminated because it exceeded its memory limit."
                ),
                "recommendation": (
                    "Review memory usage, inspect resource limits "
                    "and optimize the application."
                )
            })

    # Add generic Pod phase incidents only when no specific
    # container-level failure has been detected.
    if not incidents:

        if pod.status.phase == "Failed":
            incidents.append({
                "pod": pod_name,
                "namespace": namespace,
                "failure_type": "Failed",
                "severity": "High",
                "reason": "Pod execution failed.",
                "recommendation": "Inspect Pod events and container logs."
            })

        elif pod.status.phase == "Pending":
            incidents.append({
                "pod": pod_name,
                "namespace": namespace,
                "failure_type": "Pending",
                "severity": "Warning",
                "reason": "Pod has not reached Running state.",
                "recommendation": (
                    "Inspect Pod events, scheduling conditions "
                    "and resource availability."
                )
            })

    return incidents