from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.tenant import Tenant


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Document(Base):
    """Tenant-owned document metadata for future ACL-aware RAG.

    Phase 3 Step 1 stores the relational schema only. The existing JSON
    DocumentRegistry remains the active runtime catalog until a later
    migration step wires services to this table.
    """

    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("tenant_id", "document_id", name="uq_documents_tenant_document_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    document_name: Mapped[str] = mapped_column(String(512), nullable=False)
    document_version: Mapped[str] = mapped_column(String(64), nullable=False, default="v1")
    classification_level: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)
    # Fail-closed semantics will be enforced in later auth steps:
    # empty lists mean no role/user grants unless an explicit policy allows it.
    allowed_roles: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=lambda: [])
    allowed_users: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=lambda: [])
    ingestion_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    source_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    tenant: Mapped[Tenant] = relationship(back_populates="documents")
