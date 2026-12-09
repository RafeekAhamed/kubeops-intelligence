from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from kubernetes.client.exceptions import ApiException
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.database.models import Incident
from app.kubernetes.client import v1
from app.troubleshooting.detector import analyze_pod
from app.troubleshooting.event_analyzer import analyze_event
from app.troubleshooting.incident_service import persist_incident, reconcile_healthy_pods

router = APIRouter(
    prefix="/api/troubleshooting",
    tags=["Troubleshooting"]
)


@router.get("/incidents")
def get_incidents(
    namespace: str | None = None,
    db: Session = Depends(get_db)
):

    try:
        if namespace:
            pods = v1.list_namespaced_pod(namespace=namespace)
        else:
            pods = v1.list_pod_for_all_namespaces()

        incidents = []
        healthy_pods = []

        for pod in pods.items:

            detected_incidents = analyze_pod(pod)

            if not detected_incidents:
                healthy_pods.append(pod)

            for incident in detected_incidents:

                persist_incident(
                    db,
                    incident,
                    source="pod"
                )

                incidents.append(incident)

        reconcile_healthy_pods(db, healthy_pods)

        return {
            "total_incidents": len(incidents),
            "incidents": incidents
        }

    except ApiException as error:
        raise HTTPException(
            status_code=error.status or 500,
            detail=error.reason
        )


def get_pod_lifecycle(pod):

    if not pod:
        return "Unknown"

    container_statuses = pod.status.container_statuses or []

    for container in container_statuses:

        state = container.state
        waiting = state.waiting if state else None

        if waiting and waiting.reason in [
            "CreateContainerConfigError",
            "CrashLoopBackOff",
            "ImagePullBackOff",
            "ErrImagePull"
        ]:
            return "Active"

    if pod.status.phase == "Running":

        conditions = pod.status.conditions or []

        ready_condition = next(
            (
                condition
                for condition in conditions
                if condition.type == "Ready"
            ),
            None
        )

        if ready_condition and ready_condition.status == "True":
            return "Recovered"

    if pod.status.phase in ["Pending", "Failed"]:
        return "Active"

    return "Unknown"


@router.get("/events")
def get_events(
    namespace: str | None = None,
    db: Session = Depends(get_db)
):

    try:
        if namespace:
            events = v1.list_namespaced_event(namespace=namespace)
            pods = v1.list_namespaced_pod(namespace=namespace)
        else:
            events = v1.list_event_for_all_namespaces()
            pods = v1.list_pod_for_all_namespaces()

        pod_map = {
            (pod.metadata.namespace, pod.metadata.name): pod
            for pod in pods.items
        }

        grouped_events = {}

        for event in events.items:

            detected = analyze_event(event)

            if not detected:
                continue

            key = (
                detected["namespace"],
                detected["resource_kind"],
                detected["resource_name"],
                detected["failure_type"]
            )

            if key not in grouped_events:

                grouped_events[key] = {
                    **detected,
                    "event_records": 0,
                    "event_reasons": [],
                    "messages": [],
                    "total_occurrences": 0
                }

            incident = grouped_events[key]

            incident["event_records"] += 1
            incident["total_occurrences"] += detected["count"]

            if detected["reason"] not in incident["event_reasons"]:
                incident["event_reasons"].append(
                    detected["reason"]
                )

            if detected["message"] not in incident["messages"]:
                incident["messages"].append(
                    detected["message"]
                )

        incidents = []

        for key, incident in grouped_events.items():

            namespace_name, resource_kind, resource_name, _ = key

            if resource_kind == "Pod":

                pod = pod_map.get(
                    (namespace_name, resource_name)
                )

                incident["status"] = get_pod_lifecycle(pod)

                if pod:

                    incident["current_pod_status"] = pod.status.phase

                    container_statuses = (
                        pod.status.container_statuses or []
                    )

                    incident["ready"] = all(
                        container.ready
                        for container in container_statuses
                    ) if container_statuses else False

                    incident["restart_count"] = sum(
                        container.restart_count or 0
                        for container in container_statuses
                    )

            else:
                incident["status"] = "Unknown"


            incidents.append(incident)


        active_count = sum(
            1 for incident in incidents
            if incident["status"] == "Active"
        )

        recovered_count = sum(
            1 for incident in incidents
            if incident["status"] == "Recovered"
        )

        return {
            "total_incidents": len(incidents),
            "active_incidents": active_count,
            "recovered_incidents": recovered_count,
            "incidents": incidents
        }

    except ApiException as error:
        raise HTTPException(
            status_code=error.status or 500,
            detail=error.reason
        )


@router.get("/history")
def get_incident_history(
    namespace: str | None = None,
    status: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db)
):

    query = db.query(Incident)

    if namespace:
        query = query.filter(
            Incident.namespace == namespace
        )

    if status:
        allowed_statuses = ["Active", "Recovered", "Unknown"]

        if status not in allowed_statuses:
            raise HTTPException(
                status_code=400,
                detail="Invalid status. Use Active, Recovered or Unknown."
            )

        query = query.filter(
            Incident.status == status
        )

    records = (
        query
        .order_by(Incident.last_detected.desc())
        .limit(limit)
        .all()
    )

    return {
        "total_incidents": len(records),
        "incidents": [
            {
                "id": incident.id,
                "fingerprint": incident.fingerprint,
                "namespace": incident.namespace,
                "resource_name": incident.resource_name,
                "resource_kind": incident.resource_kind,
                "failure_type": incident.failure_type,
                "severity": incident.severity,
                "status": incident.status,
                "root_cause": incident.root_cause,
                "recommendation": incident.recommendation,
                "first_detected": incident.first_detected,
                "last_detected": incident.last_detected,
                "occurrence_count": incident.occurrence_count,
                "recovered_at": incident.recovered_at,
                "created_at": incident.created_at,
                "updated_at": incident.updated_at
            }
            for incident in records
        ]
    }


@router.get("/summary")
def get_incident_summary(
    namespace: str | None = None,
    db: Session = Depends(get_db)
):
    """
    Return incident analytics calculated directly from PostgreSQL.
    """

    query = db.query(Incident)

    if namespace:
        query = query.filter(Incident.namespace == namespace)

    total = query.count()

    active = query.filter(
        Incident.status == "Active"
    ).count()

    recovered = query.filter(
        Incident.status == "Recovered"
    ).count()

    unknown = query.filter(
        Incident.status == "Unknown"
    ).count()

    severity_rows = (
        query.with_entities(
            Incident.severity,
            func.count(Incident.id)
        )
        .group_by(Incident.severity)
        .all()
    )

    severity_breakdown = {
        severity: count
        for severity, count in severity_rows
    }

    namespace_rows = (
        query.with_entities(
            Incident.namespace,
            func.count(Incident.id).label("total"),
            func.sum(
                case(
                    (Incident.status == "Active", 1),
                    else_=0
                )
            ).label("active"),
            func.sum(
                case(
                    (Incident.status == "Recovered", 1),
                    else_=0
                )
            ).label("recovered")
        )
        .group_by(Incident.namespace)
        .order_by(func.count(Incident.id).desc())
        .all()
    )

    namespace_breakdown = [
        {
            "namespace": row.namespace,
            "total": row.total,
            "active": int(row.active or 0),
            "recovered": int(row.recovered or 0)
        }
        for row in namespace_rows
    ]

    recovery_percentage = (
        round((recovered / total) * 100, 2)
        if total > 0 else 0.0
    )

    return {
        "total_incidents": total,
        "active_incidents": active,
        "recovered_incidents": recovered,
        "unknown_incidents": unknown,
        "recovery_percentage": recovery_percentage,
        "severity_breakdown": severity_breakdown,
        "namespace_breakdown": namespace_breakdown
    }




@router.get("/incidents/search")
def search_incidents(
    namespace: str | None = None,
    status: str | None = None,
    severity: str | None = None,
    failure_type: str | None = None,
    resource_name: str | None = None,
    keyword: str | None = Query(None, min_length=1, max_length=200),
    sort_by: str = Query("first_detected"),
    sort_order: str = Query("desc"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Search and filter stored incidents with pagination."""

    query = db.query(Incident)

    if namespace:
        query = query.filter(Incident.namespace == namespace)

    if status:
        query = query.filter(Incident.status == status)

    if severity:
        query = query.filter(Incident.severity == severity)

    if failure_type:
        query = query.filter(Incident.failure_type == failure_type)

    if resource_name:
        query = query.filter(
            Incident.resource_name.ilike(f"%{resource_name}%")
        )

    search_term = keyword.strip() if keyword else None

    if search_term:
        search_pattern = f"%{search_term}%"
        query = query.filter(
            or_(
                Incident.resource_name.ilike(search_pattern),
                Incident.failure_type.ilike(search_pattern),
                Incident.root_cause.ilike(search_pattern),
                Incident.recommendation.ilike(search_pattern)
            )
        )

    total = query.count()

    sort_columns = {
        "first_detected": Incident.first_detected,
        "last_detected": Incident.last_detected,
        "created_at": Incident.created_at,
        "updated_at": Incident.updated_at,
        "severity": Incident.severity,
        "status": Incident.status,
        "namespace": Incident.namespace,
        "resource_name": Incident.resource_name,
        "failure_type": Incident.failure_type,
        "occurrence_count": Incident.occurrence_count,
    }

    if sort_by not in sort_columns:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid sort_by. Allowed values: {list(sort_columns)}"
        )

    if sort_order not in ("asc", "desc"):
        raise HTTPException(
            status_code=400,
            detail="Invalid sort_order. Use asc or desc."
        )

    sort_column = sort_columns[sort_by]

    ordering = (
        sort_column.asc()
        if sort_order == "asc"
        else sort_column.desc()
    )

    records = (
        query.order_by(ordering, Incident.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "returned": len(records),
        "has_next": offset + len(records) < total,
        "has_previous": offset > 0 and total > 0,
        "next_offset": offset + limit if offset + len(records) < total else None,
        "previous_offset": (
            min(
                max(offset - limit, 0),
                ((total - 1) // limit) * limit
            )
            if offset > 0 and total > 0
            else None
        ),
        "sorting": {
            "sort_by": sort_by,
            "sort_order": sort_order
        },
        "filters": {
            "namespace": namespace,
            "status": status,
            "severity": severity,
            "failure_type": failure_type,
            "resource_name": resource_name,
            "keyword": keyword
        },
        "incidents": [
            {
                "id": item.id,
                "namespace": item.namespace,
                "resource_name": item.resource_name,
                "resource_kind": item.resource_kind,
                "failure_type": item.failure_type,
                "severity": item.severity,
                "status": item.status,
                "root_cause": item.root_cause,
                "recommendation": item.recommendation,
                "first_detected": item.first_detected,
                "last_detected": item.last_detected,
                "occurrence_count": item.occurrence_count,
                "recovered_at": item.recovered_at
            }
            for item in records
        ]
    }

@router.get(
    "/incidents/export",
    response_class=Response,
    responses={
        200: {
            "description": "CSV file containing filtered incident records",
            "content": {
                "text/csv": {
                    "schema": {
                        "type": "string",
                        "format": "binary"
                    }
                }
            }
        }
    }
)
def export_incidents_csv(
    namespace: str | None = None,
    status: str | None = None,
    severity: str | None = None,
    keyword: str | None = Query(None, min_length=1, max_length=200),
    db: Session = Depends(get_db)
):
    """Export filtered incident records as a downloadable CSV file."""

    import csv
    import io
    from datetime import datetime, timezone
    from fastapi.responses import Response

    query = db.query(Incident)

    if namespace:
        query = query.filter(Incident.namespace == namespace)

    if status:
        query = query.filter(Incident.status == status)

    if severity:
        query = query.filter(Incident.severity == severity)

    search_term = keyword.strip() if keyword else None

    if search_term:
        search_pattern = f"%{search_term}%"
        query = query.filter(
            or_(
                Incident.resource_name.ilike(search_pattern),
                Incident.failure_type.ilike(search_pattern),
                Incident.root_cause.ilike(search_pattern),
                Incident.recommendation.ilike(search_pattern)
            )
        )

    records = (
        query.order_by(Incident.first_detected.desc())
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "ID",
        "Namespace",
        "Resource Name",
        "Resource Kind",
        "Failure Type",
        "Severity",
        "Status",
        "Root Cause",
        "Recommendation",
        "First Detected",
        "Last Detected",
        "Occurrence Count",
        "Recovered At"
    ])

    for item in records:
        writer.writerow([
            item.id,
            item.namespace,
            item.resource_name,
            item.resource_kind,
            item.failure_type,
            item.severity,
            item.status,
            item.root_cause or "",
            item.recommendation or "",
            item.first_detected.isoformat() if item.first_detected else "",
            item.last_detected.isoformat() if item.last_detected else "",
            item.occurrence_count,
            item.recovered_at.isoformat() if item.recovered_at else ""
        ])

    filename = (
        "kubeops-incidents-"
        + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        + ".csv"
    )

    return Response(
        content="\ufeff" + output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Exported-Records": str(len(records))
        }
    )

@router.get("/incidents/{incident_id}")
def get_incident_detail(
    incident_id: int,
    db: Session = Depends(get_db)
):
    """
    Retrieve complete details of an individual incident.
    """

    incident = (
        db.query(Incident)
        .filter(Incident.id == incident_id)
        .first()
    )

    if not incident:
        raise HTTPException(
            status_code=404,
            detail=f"Incident with ID {incident_id} not found."
        )

    return {
        "id": incident.id,
        "fingerprint": incident.fingerprint,
        "namespace": incident.namespace,
        "resource_name": incident.resource_name,
        "resource_kind": incident.resource_kind,
        "failure_type": incident.failure_type,
        "severity": incident.severity,
        "status": incident.status,
        "root_cause": incident.root_cause,
        "recommendation": incident.recommendation,
        "first_detected": incident.first_detected,
        "last_detected": incident.last_detected,
        "occurrence_count": incident.occurrence_count,
        "recovered_at": incident.recovered_at,
        "created_at": incident.created_at,
        "updated_at": incident.updated_at
    }


@router.get("/incidents/{incident_id}/timeline")
def get_incident_timeline(
    incident_id: int,
    db: Session = Depends(get_db)
):
    """
    Build a chronological timeline from persisted incident timestamps.
    """

    incident = (
        db.query(Incident)
        .filter(Incident.id == incident_id)
        .first()
    )

    if not incident:
        raise HTTPException(
            status_code=404,
            detail=f"Incident with ID {incident_id} not found."
        )

    timeline = [
        {
            "event": "First Detected",
            "timestamp": incident.first_detected,
            "description": "Incident was first recorded."
        }
    ]

    if incident.last_detected != incident.first_detected:
        timeline.append(
            {
                "event": "Last Observed",
                "timestamp": incident.last_detected,
                "description": (
                    f"Incident was last observed. "
                    f"Recorded occurrence count: {incident.occurrence_count}."
                )
            }
        )

    if incident.recovered_at is not None:
        timeline.append(
            {
                "event": "Recovered",
                "timestamp": incident.recovered_at,
                "description": "Incident was marked as recovered."
            }
        )

    timeline.sort(key=lambda item: item["timestamp"])

    return {
        "incident_id": incident.id,
        "resource_name": incident.resource_name,
        "failure_type": incident.failure_type,
        "current_status": incident.status,
        "occurrence_count": incident.occurrence_count,
        "timeline": timeline
    }


@router.get("/analytics/recovery")
def get_recovery_analytics(
    namespace: str | None = None,
    db: Session = Depends(get_db)
):
    """
    Calculate recovery duration metrics for recovered incidents.
    """

    query = db.query(Incident).filter(
        Incident.status == "Recovered",
        Incident.recovered_at.isnot(None)
    )

    if namespace:
        query = query.filter(Incident.namespace == namespace)

    recovered_records = query.all()

    durations = []

    for incident in recovered_records:
        if incident.first_detected and incident.recovered_at:
            duration_seconds = (
                incident.recovered_at - incident.first_detected
            ).total_seconds()

            if duration_seconds >= 0:
                durations.append(duration_seconds)

    total_recovered = len(durations)

    if durations:
        average_seconds = sum(durations) / total_recovered
        minimum_seconds = min(durations)
        maximum_seconds = max(durations)
    else:
        average_seconds = 0.0
        minimum_seconds = 0.0
        maximum_seconds = 0.0

    active_query = db.query(Incident).filter(
        Incident.status == "Active"
    )

    if namespace:
        active_query = active_query.filter(
            Incident.namespace == namespace
        )

    active_count = active_query.count()

    return {
        "total_recovered_incidents": total_recovered,
        "active_incidents": active_count,
        "average_recovery_seconds": round(average_seconds, 2),
        "minimum_recovery_seconds": round(minimum_seconds, 2),
        "maximum_recovery_seconds": round(maximum_seconds, 2),
        "average_recovery_minutes": round(average_seconds / 60, 2),
        "average_recovery_hours": round(average_seconds / 3600, 2),
        "namespace": namespace
    }


@router.get("/analytics/failures")
def get_failure_analytics(
    namespace: str | None = None,
    db: Session = Depends(get_db)
):
    """Return incident analytics grouped by failure type, severity and status."""

    query = db.query(Incident)

    if namespace:
        query = query.filter(Incident.namespace == namespace)

    total = query.count()

    failure_types = (
        query.with_entities(
            Incident.failure_type,
            func.count(Incident.id).label("count")
        )
        .group_by(Incident.failure_type)
        .order_by(func.count(Incident.id).desc())
        .all()
    )

    severities = (
        query.with_entities(
            Incident.severity,
            func.count(Incident.id).label("count")
        )
        .group_by(Incident.severity)
        .all()
    )

    statuses = (
        query.with_entities(
            Incident.status,
            func.count(Incident.id).label("count")
        )
        .group_by(Incident.status)
        .all()
    )

    return {
        "total_incidents": total,
        "namespace": namespace,
        "failure_type_breakdown": {
            item[0]: item[1] for item in failure_types
        },
        "severity_breakdown": {
            item[0]: item[1] for item in severities
        },
        "status_breakdown": {
            item[0]: item[1] for item in statuses
        }
    }


@router.get("/analytics/trends")
def get_incident_trends(
    namespace: str | None = None,
    db: Session = Depends(get_db)
):
    """Return daily incident trends for the last seven days."""

    from datetime import datetime, timedelta, timezone

    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=6)

    query = db.query(
        func.date_trunc("day", Incident.first_detected).label("day"),
        Incident.status,
        func.count(Incident.id).label("count")
    ).filter(
        Incident.first_detected >= datetime.combine(
            start_date, datetime.min.time(), tzinfo=timezone.utc
        )
    )

    if namespace:
        query = query.filter(Incident.namespace == namespace)

    rows = (
        query.group_by(
            func.date_trunc("day", Incident.first_detected),
            Incident.status
        )
        .order_by(func.date_trunc("day", Incident.first_detected))
        .all()
    )

    daily_data = {}

    for offset in range(7):
        day = start_date + timedelta(days=offset)
        daily_data[day.isoformat()] = {
            "date": day.isoformat(),
            "total": 0,
            "active": 0,
            "recovered": 0,
            "unknown": 0
        }

    for row in rows:
        day = row.day.date().isoformat()
        if day not in daily_data:
            continue

        status = row.status.lower()
        daily_data[day]["total"] += row.count

        if status in ("active", "recovered", "unknown"):
            daily_data[day][status] += row.count

    return {
        "period_days": 7,
        "namespace": namespace,
        "total_incidents": sum(
            item["total"] for item in daily_data.values()
        ),
        "daily_trends": list(daily_data.values())
    }


@router.get("/analytics/dashboard")
def get_analytics_dashboard(
    namespace: str | None = None,
    db: Session = Depends(get_db)
):
    """Return consolidated incident analytics for the dashboard."""

    from datetime import datetime, timedelta, timezone

    query = db.query(Incident)

    if namespace:
        query = query.filter(Incident.namespace == namespace)

    total = query.count()

    failure_types = (
        query.with_entities(
            Incident.failure_type,
            func.count(Incident.id)
        )
        .group_by(Incident.failure_type)
        .all()
    )

    severities = (
        query.with_entities(
            Incident.severity,
            func.count(Incident.id)
        )
        .group_by(Incident.severity)
        .all()
    )

    statuses = (
        query.with_entities(
            Incident.status,
            func.count(Incident.id)
        )
        .group_by(Incident.status)
        .all()
    )

    active_count = query.filter(
        Incident.status == "Active"
    ).count()

    recovered_count = query.filter(
        Incident.status == "Recovered"
    ).count()

    recovered_records = query.filter(
        Incident.status == "Recovered",
        Incident.recovered_at.isnot(None)
    ).all()

    durations = [
        (item.recovered_at - item.first_detected).total_seconds()
        for item in recovered_records
        if item.first_detected
        and item.recovered_at
        and (item.recovered_at - item.first_detected).total_seconds() >= 0
    ]

    average_recovery = (
        sum(durations) / len(durations) if durations else 0.0
    )

    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=6)

    trend_query = db.query(
        func.date_trunc("day", Incident.first_detected).label("day"),
        Incident.status,
        func.count(Incident.id).label("count")
    ).filter(
        Incident.first_detected >= datetime.combine(
            start_date,
            datetime.min.time(),
            tzinfo=timezone.utc
        )
    )

    if namespace:
        trend_query = trend_query.filter(
            Incident.namespace == namespace
        )

    trend_rows = (
        trend_query.group_by(
            func.date_trunc("day", Incident.first_detected),
            Incident.status
        )
        .order_by(func.date_trunc("day", Incident.first_detected))
        .all()
    )

    daily_trends = {}

    for offset in range(7):
        day = start_date + timedelta(days=offset)
        daily_trends[day.isoformat()] = {
            "date": day.isoformat(),
            "total": 0,
            "active": 0,
            "recovered": 0,
            "unknown": 0
        }

    for row in trend_rows:
        day = row.day.date().isoformat()

        if day not in daily_trends:
            continue

        status = row.status.lower()
        daily_trends[day]["total"] += row.count

        if status in ("active", "recovered", "unknown"):
            daily_trends[day][status] += row.count

    namespace_rows = (
        query.with_entities(
            Incident.namespace,
            func.count(Incident.id),
            func.sum(
                case((Incident.status == "Active", 1), else_=0)
            ),
            func.sum(
                case((Incident.status == "Recovered", 1), else_=0)
            )
        )
        .group_by(Incident.namespace)
        .all()
    )

    namespace_breakdown = [
        {
            "namespace": row[0],
            "total": row[1],
            "active": row[2],
            "recovered": row[3]
        }
        for row in namespace_rows
    ]

    return {
        "namespace": namespace,
        "summary": {
            "total_incidents": total,
            "active_incidents": active_count,
            "recovered_incidents": recovered_count,
            "recovery_percentage": round(
                recovered_count / total * 100, 2
            ) if total else 0.0
        },
        "failure_type_breakdown": {
            row[0]: row[1] for row in failure_types
        },
        "severity_breakdown": {
            row[0]: row[1] for row in severities
        },
        "status_breakdown": {
            row[0]: row[1] for row in statuses
        },
        "recovery_analytics": {
            "total_recovered_incidents": len(durations),
            "active_incidents": active_count,
            "average_recovery_seconds": round(average_recovery, 2),
            "minimum_recovery_seconds": round(
                min(durations), 2
            ) if durations else 0.0,
            "maximum_recovery_seconds": round(
                max(durations), 2
            ) if durations else 0.0
        },
        "daily_trends": list(daily_trends.values()),
        "namespace_breakdown": namespace_breakdown
    }
