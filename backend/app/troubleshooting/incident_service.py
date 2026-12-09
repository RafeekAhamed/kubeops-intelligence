import hashlib
from datetime import datetime, timezone

from sqlalchemy import case, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database.models import Incident


def generate_fingerprint(
    namespace: str,
    resource_kind: str,
    resource_name: str,
    failure_type: str
) -> str:

    identity = "|".join([
        namespace,
        resource_kind,
        resource_name,
        failure_type
    ])

    return hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()


def persist_incident(
    db: Session,
    incident: dict,
    source: str = "event"
):

    namespace = incident.get("namespace")
    resource_kind = incident.get("resource_kind", "Pod")

    resource_name = (
        incident.get("resource_name")
        or incident.get("pod")
    )

    failure_type = incident.get("failure_type")

    if not all([
        namespace,
        resource_kind,
        resource_name,
        failure_type
    ]):
        raise ValueError("Incident is missing required identity fields.")

    fingerprint = generate_fingerprint(
        namespace,
        resource_kind,
        resource_name,
        failure_type
    )

    now = datetime.now(timezone.utc)

    last_timestamp = incident.get("last_timestamp")

    if last_timestamp:
        last_detected = datetime.fromisoformat(
            last_timestamp.replace("Z", "+00:00")
        )
    else:
        last_detected = now

    if last_detected.tzinfo is None:
        last_detected = last_detected.replace(
            tzinfo=timezone.utc
        )

    status = incident.get("status", "Active")

    if status not in ["Active", "Recovered", "Unknown"]:
        status = "Unknown"

    occurrence_count = max(
        1,
        int(
            incident.get(
                "total_occurrences",
                incident.get("count", 1)
            ) or 1
        )
    )

    root_cause = (
        incident.get("message")
        or incident.get("reason")
    )

    if source == "pod":
        root_cause = incident.get("reason")

    statement = insert(Incident).values(
        fingerprint=fingerprint,
        namespace=namespace,
        resource_name=resource_name,
        resource_kind=resource_kind,
        failure_type=failure_type,
        severity=incident.get("severity", "Warning"),
        status=status,
        root_cause=root_cause,
        recommendation=incident.get("recommendation"),
        first_detected=now,
        last_detected=last_detected,
        occurrence_count=occurrence_count,
        recovered_at=now if status == "Recovered" else None,
        created_at=now,
        updated_at=now
    )

    statement = statement.on_conflict_do_update(
        index_elements=[Incident.fingerprint],
        set_={
            "severity": statement.excluded.severity,
            "status": statement.excluded.status,
            "root_cause": statement.excluded.root_cause,
            "recommendation": statement.excluded.recommendation,
            "last_detected": func.greatest(
                Incident.last_detected,
                statement.excluded.last_detected
            ),
            "occurrence_count": func.greatest(
                Incident.occurrence_count,
                statement.excluded.occurrence_count
            ),
            "recovered_at": case(
                (
                    statement.excluded.status == "Active",
                    None
                ),
                (
                    (
                        statement.excluded.status == "Recovered"
                    ) & (
                        Incident.status != "Recovered"
                    ),
                    now
                ),
                else_=Incident.recovered_at
            ),
            "updated_at": now
        }
    )

    db.execute(statement)
    db.commit()

    return fingerprint

def reconcile_healthy_pods(db: Session, pods) -> int:
    """
    Mark existing Pod incidents as recovered only when
    the corresponding Pod is confirmed Running and Ready.
    """

    recovered_count = 0
    now = datetime.now(timezone.utc)

    for pod in pods:

        if not pod.metadata or not pod.status:
            continue

        if pod.status.phase != "Running":
            continue

        conditions = pod.status.conditions or []

        ready_condition = next(
            (
                condition
                for condition in conditions
                if condition.type == "Ready"
            ),
            None
        )

        if not ready_condition or ready_condition.status != "True":
            continue

        result = (
            db.query(Incident)
            .filter(
                Incident.namespace == pod.metadata.namespace,
                Incident.resource_name == pod.metadata.name,
                Incident.resource_kind == "Pod",
                Incident.status == "Active"
            )
            .update(
                {
                    Incident.status: "Recovered",
                    Incident.recovered_at: now,
                    Incident.updated_at: now
                },
                synchronize_session=False
            )
        )

        recovered_count += result

    if recovered_count:
        db.commit()

    return recovered_count
