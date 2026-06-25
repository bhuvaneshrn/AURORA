"""
AURORA Agent Skill — Disaster Assessment
-----------------------------------------
Demonstrates the ADK "Agent Skill" concept:
A reusable, composable capability that can be invoked by any agent
in the AURORA pipeline via the Agents CLI or programmatically.

This skill provides a structured disaster assessment that any agent
can call as a sub-task, encapsulating the domain logic for:
  1. Severity scoring from raw signal data
  2. Resource requirement estimation
  3. Agency routing recommendations

Usage via Agents CLI:
  adk run aurora_skill --input '{"type":"earthquake","magnitude":6.8,"location":[23.25,70.05]}'

Usage programmatically (from any LlmAgent):
  result = await assess_disaster(type="earthquake", magnitude=6.8, location=[23.25, 70.05])
"""

import json
from google.adk.tools import FunctionTool


# ── Skill: Disaster Assessment ──────────────────────────────────────────────

async def assess_disaster(
    disaster_type: str,
    magnitude: float,
    location: list,
    population_density: str = "high"
) -> str:
    """
    ADK Agent Skill: Assess a disaster event and return structured response plan.

    This skill encapsulates domain expertise for Indian disaster response:
    - Severity scoring based on magnitude and population density
    - Resource requirements mapped to India's NDRF/SDRF structure
    - Agency routing following NDMA coordination protocols

    Args:
        disaster_type: Type of disaster (earthquake, flood, cyclone, fire)
        magnitude: Magnitude/severity (1-10 for earthquakes, Richter scale)
        location: [latitude, longitude] of epicenter/origin
        population_density: "low" | "medium" | "high" | "very_high"

    Returns:
        JSON string with severity_score, priority, required_resources, agencies
    """

    # Severity matrix: disaster type × magnitude → base score (0-10)
    BASE_SEVERITY = {
        "earthquake":   min(10, magnitude * 1.1),          # Richter amplified
        "flood":        min(10, magnitude * 1.0),
        "cyclone":      min(10, magnitude * 0.9),
        "fire":         min(10, magnitude * 0.8),
        "default":      min(10, magnitude),
    }
    base = BASE_SEVERITY.get(disaster_type, BASE_SEVERITY["default"])

    # Population density multiplier — higher density = more resource need
    DENSITY_MULTIPLIER = {
        "low": 0.7, "medium": 0.85, "high": 1.0, "very_high": 1.15
    }
    multiplier = DENSITY_MULTIPLIER.get(population_density, 1.0)
    severity_score = round(min(10.0, base * multiplier), 2)

    # Priority assignment (mirrors TriageAgent logic for consistency)
    if severity_score >= 8.0:
        priority = "P1_CRITICAL"
    elif severity_score >= 6.0:
        priority = "P2_HIGH"
    elif severity_score >= 4.0:
        priority = "P3_MEDIUM"
    else:
        priority = "P4_LOW"

    # Resource requirements — India-specific (NDRF, SDRF, IAF)
    RESOURCE_MAP = {
        "earthquake": {
            "P1_CRITICAL": {
                "ndrf_teams": 4,        # National Disaster Response Force
                "sdrf_teams": 8,        # State Disaster Response Force
                "ambulances": 10,
                "iaf_helicopters": 2,   # Indian Air Force
                "field_hospitals": 2,
            },
            "P2_HIGH": {
                "ndrf_teams": 2, "sdrf_teams": 4,
                "ambulances": 5, "iaf_helicopters": 1,
            },
            "P3_MEDIUM": {
                "sdrf_teams": 2, "ambulances": 3,
            },
        },
        "flood": {
            "P1_CRITICAL": {
                "ndrf_teams": 6, "boats": 20,
                "iaf_helicopters": 4, "relief_camps": 10,
            },
        },
    }

    resources = (RESOURCE_MAP
                 .get(disaster_type, {})
                 .get(priority, {"sdrf_teams": 2, "ambulances": 3}))

    # Agency routing — follows NDMA coordination protocol
    AGENCY_MAP = {
        "P1_CRITICAL": [
            "NDMA (National Disaster Management Authority)",
            "NDRF (National Disaster Response Force)",
            "Ministry of Home Affairs",
            "Indian Army (if requested)",
            "Indian Red Cross",
            "State Chief Secretary",
        ],
        "P2_HIGH": [
            "SDRF (State Disaster Response Force)",
            "District Collector",
            "State Health Department",
            "Indian Red Cross",
        ],
        "P3_MEDIUM": [
            "District Collector",
            "Local Municipal Corporation",
            "Civil Hospital",
        ],
        "P4_LOW": ["Local Municipal Corporation"],
    }
    agencies = AGENCY_MAP.get(priority, [])

    # Estimated response time (minutes) based on priority
    RESPONSE_TIME = {
        "P1_CRITICAL": 15,
        "P2_HIGH": 30,
        "P3_MEDIUM": 60,
        "P4_LOW": 120,
    }

    return json.dumps({
        "skill": "disaster_assessment",
        "input": {
            "disaster_type": disaster_type,
            "magnitude": magnitude,
            "location": location,
            "population_density": population_density,
        },
        "assessment": {
            "severity_score":         severity_score,
            "priority":               priority,
            "required_resources":     resources,
            "notify_agencies":        agencies,
            "target_response_min":    RESPONSE_TIME[priority],
            "field_hospital_needed":  severity_score >= 7.5,
            "iaf_activation_needed":  severity_score >= 8.5,
        },
        "india_context": {
            "ndma_protocol":  "Activate District EOC → State EOC → National EOC",
            "coordination":   "NDMA coordinates, NDRF executes, State provides logistics",
            "medical_chain":  "EMRI 108 → District Hospital → Tertiary Care",
        }
    }, indent=2)


async def get_india_emergency_contacts(state: str = "Gujarat") -> str:
    """
    ADK Agent Skill: Get emergency contact numbers for an Indian state.
    Used by the Comms Coordinator Agent for notifications.
    """
    # Real emergency contact structure (illustrative — use actual contacts in production)
    CONTACTS = {
        "Gujarat": {
            "SDMA":          "079-23251900",   # State Disaster Management Authority
            "SDRF":          "079-23257050",
            "Civil Hospital Ahmedabad": "079-22681700",
            "EMRI 108":      "108",
            "Fire":          "101",
            "Police":        "100",
            "NDRF 5th Bn":   "079-23297190",   # Gujarat NDRF battalion
        },
        "Delhi": {
            "DDMA":          "011-23438252",   # Delhi Disaster Management Authority
            "Civil Defence": "011-23438100",
            "AIIMS":         "011-26588500",
            "EMRI 108":      "108",
        },
        "Maharashtra": {
            "SDMA":          "022-22025050",
            "BMC Disaster":  "022-22694725",
            "KEM Hospital":  "022-24107000",
            "EMRI 108":      "108",
        }
    }
    contacts = CONTACTS.get(state, CONTACTS["Gujarat"])
    return json.dumps({
        "state": state,
        "emergency_contacts": contacts,
        "national": {
            "NDMA Helpline": "1078",
            "NDRF":          "011-24363260",
            "PM Relief Fund": "011-23012312",
        }
    })


# ── Expose as ADK FunctionTools ──────────────────────────────────────────────

# These tools are registered with any LlmAgent that needs disaster assessment
AURORA_SKILL_TOOLS = [
    FunctionTool(assess_disaster),
    FunctionTool(get_india_emergency_contacts),
]


# ── CLI Demo ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    """
    Demo: Run the skill directly from command line.
    This demonstrates the Agent Skill concept — a capability that can be
    invoked standalone or composed into a larger agent pipeline.

    Run: python agents/adk_skill.py
    """
    import asyncio

    async def demo():
        print("=== AURORA Agent Skill: Disaster Assessment ===\n")

        # Test Case 1: Kutch earthquake
        result = await assess_disaster(
            disaster_type="earthquake",
            magnitude=6.8,
            location=[23.25, 70.05],
            population_density="high"
        )
        print("Kutch M6.8 Earthquake Assessment:")
        print(result)
        print()

        # Test Case 2: Delhi earthquake
        result2 = await assess_disaster(
            disaster_type="earthquake",
            magnitude=5.9,
            location=[28.61, 77.21],
            population_density="very_high"  # Delhi = extreme density
        )
        print("Delhi M5.9 Assessment:")
        print(result2)
        print()

        # Test Case 3: Emergency contacts
        contacts = await get_india_emergency_contacts("Gujarat")
        print("Gujarat Emergency Contacts:")
        print(contacts)

    asyncio.run(demo())
