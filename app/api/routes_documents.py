from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.api.deps import get_document_service
from app.schemas import (
    DocumentIngestRequest,
    DocumentIngestResponse,
    DocumentListResponse,
    DocumentUploadResponse,
)
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_documents(
    files: list[UploadFile] = File(...),
    service: DocumentService = Depends(get_document_service),
):
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    payloads: list[tuple[str, bytes]] = []
    for upload in files:
        filename = upload.filename or "upload.bin"
        suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
        if suffix not in {"pdf", "txt", "md"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type for {filename}. Allowed: pdf, txt, md",
            )
        payloads.append((filename, await upload.read()))
    return service.save_uploads(payloads)


@router.post("/ingest", response_model=DocumentIngestResponse)
def ingest_documents(
    payload: DocumentIngestRequest | None = None,
    service: DocumentService = Depends(get_document_service),
):
    body = payload or DocumentIngestRequest()
    return service.ingest_from_request(paths=body.paths, source_root=body.source_root)


@router.get("", response_model=DocumentListResponse)
def list_documents(service: DocumentService = Depends(get_document_service)):
    documents = service.list_documents()
    return DocumentListResponse(documents=documents, total=len(documents))
