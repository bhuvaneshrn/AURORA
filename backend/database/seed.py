"""
Seed resources — positioned around Bhuj, Gujarat, India
(India's most seismically active region — 2001 Bhuj M7.7)
"""

from models.resource import Resource, ResourceType, ResourceStatus
from database.store import store

# Resources spread around Bhuj / Kutch district
# Real NDRF battalion base: Gandhinagar (23.22N, 72.65E)
# Bhuj Civil Hospital: 23.25N, 69.67E

RESOURCES = [
    # Ambulances — district hospitals
    {"type": ResourceType.AMBULANCE, "name": "AMB-01 Bhuj",       "location": [23.2520, 69.6700], "capacity": 2},
    {"type": ResourceType.AMBULANCE, "name": "AMB-02 Anjar",      "location": [23.1120, 70.0280], "capacity": 2},
    {"type": ResourceType.AMBULANCE, "name": "AMB-03 Gandhidham", "location": [23.0750, 70.1330], "capacity": 2},
    {"type": ResourceType.AMBULANCE, "name": "AMB-04 Mandvi",     "location": [22.8330, 69.3500], "capacity": 2},
    {"type": ResourceType.AMBULANCE, "name": "AMB-05 Rapar",      "location": [23.5670, 70.6330], "capacity": 2},
    {"type": ResourceType.AMBULANCE, "name": "AMB-06 Nakhatrana", "location": [23.3330, 69.2670], "capacity": 2},

    # NDRF Search & Rescue Teams
    {"type": ResourceType.SEARCH_RESCUE_TEAM, "name": "NDRF-Alpha",   "location": [23.2200, 72.6500], "capacity": 45},
    {"type": ResourceType.SEARCH_RESCUE_TEAM, "name": "NDRF-Bravo",   "location": [23.0330, 72.5870], "capacity": 45},
    {"type": ResourceType.SEARCH_RESCUE_TEAM, "name": "SAR-Gujarat-1","location": [23.2500, 69.6670], "capacity": 20},
    {"type": ResourceType.SEARCH_RESCUE_TEAM, "name": "SAR-Gujarat-2","location": [23.1000, 70.0500], "capacity": 20},

    # Fire Brigades
    {"type": ResourceType.FIRE_TRUCK, "name": "Fire-Bhuj-1",      "location": [23.2530, 69.6680], "capacity": 6},
    {"type": ResourceType.FIRE_TRUCK, "name": "Fire-Bhuj-2",      "location": [23.2480, 69.6720], "capacity": 6},
    {"type": ResourceType.FIRE_TRUCK, "name": "Fire-Gandhidham",  "location": [23.0750, 70.1330], "capacity": 6},

    # Field Hospitals — DRDO / Army Medical Corps
    {"type": ResourceType.FIELD_HOSPITAL, "name": "Army-FH-North", "location": [23.3500, 69.8000], "capacity": 100},
    {"type": ResourceType.FIELD_HOSPITAL, "name": "Army-FH-South", "location": [23.1000, 70.2000], "capacity": 100},

    # Water Supply
    {"type": ResourceType.WATER_SUPPLY, "name": "Water-01", "location": [23.2500, 69.7000], "capacity": 1},
    {"type": ResourceType.WATER_SUPPLY, "name": "Water-02", "location": [23.1500, 70.0000], "capacity": 1},
    {"type": ResourceType.WATER_SUPPLY, "name": "Water-03", "location": [23.3000, 69.5000], "capacity": 1},

    # Emergency Shelters — Schools / stadiums
    {"type": ResourceType.EMERGENCY_SHELTER, "name": "Shelter-Bhuj-Stadium",  "location": [23.2600, 69.6600], "capacity": 500},
    {"type": ResourceType.EMERGENCY_SHELTER, "name": "Shelter-Gandhidham",    "location": [23.0800, 70.1200], "capacity": 500},

    # IAF Helicopters — Bhuj Air Force Station
    {"type": ResourceType.HELICOPTER, "name": "IAF-Heli-01", "location": [23.2877, 69.6701], "capacity": 6},
    {"type": ResourceType.HELICOPTER, "name": "IAF-Heli-02", "location": [23.2900, 69.6680], "capacity": 6},

    # HAZMAT
    {"type": ResourceType.HAZMAT_UNIT, "name": "HAZMAT-Kandla", "location": [23.0330, 70.2170], "capacity": 8},

    # Police
    {"type": ResourceType.POLICE_UNIT, "name": "Police-Bhuj-1",    "location": [23.2550, 69.6650], "capacity": 10},
    {"type": ResourceType.POLICE_UNIT, "name": "Police-Anjar",      "location": [23.1120, 70.0280], "capacity": 10},

    # Utility Crews — DGVCL (power), GWSSB (water)
    {"type": ResourceType.UTILITY_CREW, "name": "DGVCL-Power-01", "location": [23.2400, 69.6800], "capacity": 5},
    {"type": ResourceType.UTILITY_CREW, "name": "GWSSB-Water-01", "location": [23.2600, 69.6500], "capacity": 5},
]


async def seed_resources():
    for r in RESOURCES:
        resource = Resource(
            type=r["type"],
            name=r["name"],
            location=r["location"],
            capacity=r.get("capacity", 1),
            status=ResourceStatus.AVAILABLE,
        )
        await store.save_resource(resource)
    print(f"✅ Seeded {len(RESOURCES)} resources (Kutch/Gujarat, India)")
