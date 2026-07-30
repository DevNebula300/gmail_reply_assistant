import datetime
import uuid

from sqlalchemy import Column, DateTime, Float, String
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base


class MetricEvent(Base):
    __tablename__ = "metric_events"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    event_type = Column(String, nullable=False, index=True)
    user_id = Column(String, nullable=True, index=True)
    timestamp = Column(DateTime(timezone=True), default=datetime.datetime.utcnow, index=True)
    value = Column(Float, nullable=True)
    metadata_ = Column("metadata", JSONB, nullable=True)
