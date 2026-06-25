from enum import Enum
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
import uuid


class ResourceType(str, Enum):
    AMBULANCE           = "ambulance"
    SEARCH_RESCUE_TEAM  = "search_rescue_team"
    FIRE_TRUCK          = "fire_truck"
    FIELD_HOSPITAL      = "field_hospital"
    WATER_SUPPLY        = "water_supply_truck"
    EMERGENCY_SHELTER   = "emergency_shelter"
    HELICOPTER          = "helicopter"
    HAZMAT_UNIT         = "hazmat_unit"
    POLICE_UNIT         = "police_unit"
    UTILITY_CREW        = "utility_crew"


class ResourceStatus(str, Enum):
    AVAILABLE   = "available"
    DISPATCHED  = "dispatched"
    EN_ROUTE    = "en_route"
    ON_SCENE    = "on_scene"
    RETURNING   = "returning"
    UNAVAILABLE = "unavailable"
    MAINTENANCE = "maintenance"


class Resource(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: ResourceType
    name: str
    status: ResourceStatus = ResourceStatus.AVAILABLE
    location: list[float]                          # [lat, lon]
    capacity: int = 1
    current_incident_id: Optional[str] = None
    eta_minutes: Optional[int] = None
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    contact: Optional[str] = None
    notes: Optional[str] = None

    class Config:
        use_enum_values = True
