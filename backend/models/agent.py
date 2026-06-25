from enum import Enum
from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, Field
import uuid


class AgentStatus(str, Enum):
    IDLE       = "idle"
    RUNNING    = "running"
    WAITING    = "waiting"
    COMPLETED  = "completed"
    ERROR      = "error"


class HITLTier(str, Enum):
    TIER1_AUTO     = "tier1_auto"      # Execute automatically
    TIER2_APPROVE  = "tier2_approve"   # Needs human approval
    TIER3_ESCALATE = "tier3_escalate"  # Escalate to senior officer


class AgentMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    from_agent: str
    to_agent: Optional[str] = None       # None = broadcast
    content: str
    payload: Optional[dict] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    session_id: Optional[str] = None


class HITLRequest(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tier: HITLTier
    requesting_agent: str
    action_type: str
    action_description: str
    reasoning: str
    incident_id: Optional[str] = None
    resource_ids: list[str] = Field(default_factory=list)
    estimated_impact: Optional[str] = None
    urgency_seconds: Optional[int] = None   # how long before auto-escalate
    created_at: datetime = Field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution: Optional[str] = None        # "approved" | "rejected"
    rejection_reason: Optional[str] = None
