from enum import Enum
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
import uuid


class IncidentStatus(str, Enum):
    REPORTED   = "reported"
    VERIFIED   = "verified"
    TRIAGED    = "triaged"
    ASSIGNED   = "assigned"
    RESPONDING = "responding"
    RESOLVED   = "resolved"
    CLOSED     = "closed"


class IncidentPriority(str, Enum):
    P1_CRITICAL = "P1_CRITICAL"   # Immediate life threat
    P2_HIGH     = "P2_HIGH"       # Serious injury / major damage
    P3_MEDIUM   = "P3_MEDIUM"     # Moderate impact
    P4_LOW      = "P4_LOW"        # Minor / informational


class Incident(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: str
    status: IncidentStatus = IncidentStatus.REPORTED
    priority: Optional[IncidentPriority] = None
    location: list[float]                          # [lat, lon]
    severity_score: float = Field(ge=0.0, le=10.0)
    affected_count: Optional[int] = None
    description: str = ""
    source_signal_ids: list[str] = Field(default_factory=list)
    assigned_resources: list[str] = Field(default_factory=list)
    assigned_agent: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = None
    triage_notes: Optional[str] = None
    routing_info: Optional[dict] = None

    class Config:
        use_enum_values = True
