"""Healthcare resource catalog endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import DbSession
from app.core.exceptions import NotFoundError
from app.schemas.resource import (
    ResourceListResponse,
    ResourceRead,
    ResourceType,
    ResourceTypesResponse,
    resource_to_read,
)
from app.services.resource_service import ResourceService

router = APIRouter(prefix="/resources", tags=["resources"])


@router.get("", response_model=ResourceListResponse)
def list_resources(
    db: DbSession,
    resource_type: ResourceType | None = None,
    q: str | None = Query(default=None, max_length=200),
    city: str | None = Query(default=None, max_length=128),
    language: str | None = Query(default=None, max_length=16),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ResourceListResponse:
    resources = ResourceService(db).list_resources(
        resource_type=resource_type,
        query=q,
        city=city,
        language=language,
        limit=limit,
        offset=offset,
    )
    items = [resource_to_read(resource) for resource in resources]
    return ResourceListResponse(count=len(items), items=items)


@router.get("/types", response_model=ResourceTypesResponse)
def resource_types(db: DbSession) -> ResourceTypesResponse:
    counts = ResourceService(db).type_counts()
    return ResourceTypesResponse(
        total=sum(counts.values()),
        counts=[
            {"resource_type": key, "count": value}
            for key, value in sorted(counts.items())
        ],
    )


@router.get("/{resource_id}", response_model=ResourceRead)
def get_resource(resource_id: int, db: DbSession) -> ResourceRead:
    resource = ResourceService(db).get_resource(resource_id)
    if resource is None:
        raise NotFoundError("Resource not found")
    return resource_to_read(resource)
