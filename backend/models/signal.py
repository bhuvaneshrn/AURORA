from enum import Enum
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
import uuid


class SignalType(str, Enum):
    SEISMIC_EVENT      = "seismic_event"
    STRUCTURAL_COLLAPSE = "structural_collapse"
    TRAPPED_PERSONS    = "trapped_persons"
    FIRE               = "fire"
    GAS_LEAK           = "gas_leak"
    ROAD_BLOCKED       = "road_blocked"
    POWER_OUTAGE       = "power_outage"
    HOSPITAL_CAPACITY  = "hospital_capacity"
    WATER_MAIN_BREAK   = "water_main_break"
    AFTERSHOCK         = "aftershock"
    MEDICAL_EMERGENCY  = "medical_emergency"
    EVACUATION_NEEDED  = "evacuation_needed"
    FLOOD              = "flood"
    UNKNOWN            = "unknown"


class SignalSource(str, Enum):
    NOAA_SEISMIC      = "noaa_seismic"
    USGS_API          = "usgs_api"
    FEMA_FEED         = "fema_feed"
    EMERGENCY_CALL    = "emergency_call"
    OFFICIAL_FEED     = "official_feed"
    SENSOR_NETWORK    = "sensor_network"
    UTILITY_SENSOR    = "utility_sensor"
    SOCIAL_MEDIA      = "social_media"
    FIELD_REPORT      = "field_report"
    HOSPITAL_SYSTEM   = "hospital_system"


class CrisisSignal(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: SignalType
    source: SignalSource
    severity: int = Field(ge=1, le=10, description="1=low, 10=critical")
    location: list[float] = Field(description="[latitude, longitude]")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    details: Optional[str] = None
    verified: bool = False
    credibility_score: float = Field(default=0.5, ge=0.0, le=1.0)
    is_duplicate: bool = False
    affected_count: Optional[int] = None
    raw_data: Optional[dict] = None

    class Config:
        use_enum_values = True
