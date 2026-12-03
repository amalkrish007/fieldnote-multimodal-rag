from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_query_service
from app.schemas import QueryRequest, QueryResponse
from app.services.query_service import QueryService

router = APIRouter(tags=["query"])


@router.post("/query", response_model=QueryResponse)
def query(
    payload: QueryRequest,
    service: QueryService = Depends(get_query_service),
):
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    return service.query(payload)
