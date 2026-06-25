from enum import Enum
from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, Field
import uuid


class AgentIdentity(str, Enum):
    CRISIS_COMMANDER   = "crisis_commander"
    SIGNAL_INGESTION   = "signal_ingestion"
    VERIFICATION       = "verification"
    TRIAGE             = "triage"
    RESOURCE_ALLOCATOR = "resource_allocator"
    ROUTING            = "routing"
    COMMS_COORDINATOR  = "comms_coordinator"
    MEDICAL            = "medical"
    SITUATION_REPORTER = "situation_reporter"
    SYSTEM             = "system"
    HUMAN_OPERATOR     = "human_operator"


class AuditAction(str, Enum):
    # Signal lifecycle
    SIGNAL_RECEIVED    = "signal_received"
    SIGNAL_VERIFIED    = "signal_verified"
    SIGNAL_REJECTED    = "signal_rejected"
    SIGNAL_DUPLICATE   = "signal_duplicate"

    # Incident lifecycle
    INCIDENT_CREATED   = "incident_created"
    INCIDENT_TRIAGED   = "incident_triaged"
    INCIDENT_ASSIGNED  = "incident_assigned"
    INCIDENT_RESOLVED  = "incident_resolved"

    # Resource actions
    RESOURCE_DISPATCHED = "resource_dispatched"
    RESOURCE_RECALLED   = "resource_recalled"
    RESOURCE_UPDATED    = "resource_updated"

    # Agent decisions
    AGENT_DECISION     = "agent_decision"
    AGENT_TOOL_CALL    = "agent_tool_call"
    AGENT_ERROR        = "agent_error"

    # HITL
    HITL_REQUESTED     = "hitl_requested"
    HITL_APPROVED      = "hitl_approved"
    HITL_REJECTED      = "hitl_rejected"
    HITL_ESCALATED     = "hitl_escalated"

    # Comms
    NOTIFICATION_SENT  = "notification_sent"
    REPORT_GENERATED   = "report_generated"


class AuditEntry(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    agent: AgentIdentity
    action: AuditAction
    incident_id: Optional[str] = None
    resource_id: Optional[str] = None
    signal_id: Optional[str] = None
    details: Optional[str] = None
    payload: Optional[dict] = None
    session_id: Optional[str] = None
    # Security fields
    ip_address: Optional[str] = None
    approved_by: Optional[str] = None

    class Config:
        use_enum_values = True
