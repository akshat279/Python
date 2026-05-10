import json
import logging
from datetime import datetime
from utils import logger

SERVICENOW_CONFIG = {
    "instance_url": "https://your-instance.service-now.com",
    "api_endpoint": "/api/now/table/incident",
    "username": "",
    "password": "",
    "enabled": False,
}

PRIORITY_MAP = {
    "P1": "1",
    "P2": "2",
    "P3": "3",
    "P4": "4",
}

IMPACT_MAP = {
    "P1": "1",
    "P2": "2",
    "P3": "2",
    "P4": "3",
}

URGENCY_MAP = {
    "P1": "1",
    "P2": "2",
    "P3": "2",
    "P4": "3",
}


class ServiceNowIntegration:

    _incidents = []
    _next_sim_id = 1001

    @classmethod
    def create_incident(cls, ticket_id, employee_name, department,
                        issue_description, category, priority):
        payload = {
            "short_description": f"[{ticket_id}] {category} - {issue_description[:100]}",
            "description": (
                f"Issue reported by {employee_name} ({department}).\n\n"
                f"Category: {category}\n"
                f"Internal Ticket ID: {ticket_id}\n\n"
                f"Description:\n{issue_description}"
            ),
            "caller_id": employee_name,
            "category": category,
            "priority": PRIORITY_MAP.get(priority, "4"),
            "impact": IMPACT_MAP.get(priority, "3"),
            "urgency": URGENCY_MAP.get(priority, "3"),
            "assignment_group": "IT Support",
            "state": "1",
            "contact_type": "Self-service",
        }

        if SERVICENOW_CONFIG["enabled"]:
            return cls._create_real_incident(payload)
        else:
            return cls._simulate_incident(payload, ticket_id, priority)

    @classmethod
    def _create_real_incident(cls, payload):
        try:
            import requests

            url = f"{SERVICENOW_CONFIG['instance_url']}{SERVICENOW_CONFIG['api_endpoint']}"
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json",
            }
            auth = (SERVICENOW_CONFIG["username"], SERVICENOW_CONFIG["password"])

            response = requests.post(
                url, json=payload, headers=headers, auth=auth, timeout=30
            )
            response.raise_for_status()

            result = response.json().get("result", {})
            incident_data = {
                "incident_number": result.get("number", "Unknown"),
                "sys_id": result.get("sys_id", ""),
                "state": "New",
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "url": f"{SERVICENOW_CONFIG['instance_url']}/incident.do?sys_id={result.get('sys_id', '')}",
            }

            cls._incidents.append(incident_data)
            logger.info(
                f"ServiceNow Incident Created: {incident_data['incident_number']} "
                f"(sys_id: {incident_data['sys_id']})"
            )
            return incident_data

        except ImportError:
            logger.error("'requests' library not installed. Cannot call ServiceNow API.")
            return cls._simulate_incident(payload, payload.get("short_description", ""), "P4")
        except Exception as e:
            logger.error(f"ServiceNow API Error: {e}")
            return {"error": str(e), "incident_number": None}

    @classmethod
    def _simulate_incident(cls, payload, ticket_id, priority):
        sim_number = f"INC{cls._next_sim_id:07d}"
        sim_sys_id = f"sim_{datetime.now().strftime('%Y%m%d%H%M%S')}_{cls._next_sim_id}"
        cls._next_sim_id += 1

        incident_data = {
            "incident_number": sim_number,
            "sys_id": sim_sys_id,
            "state": "New",
            "priority": PRIORITY_MAP.get(priority, "4"),
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "linked_ticket": ticket_id,
            "url": f"https://your-instance.service-now.com/incident.do?sys_id={sim_sys_id}",
            "simulation": True,
        }

        cls._incidents.append(incident_data)

        logger.info(
            f"[SERVICENOW] Incident Created: {sim_number} | "
            f"Priority: {priority} | Linked to: {ticket_id}"
        )
        logger.debug(
            f"[SERVICENOW] API Payload: {json.dumps(payload, indent=2)}"
        )

        print(f"  [SERVICENOW] Incident: {sim_number} (auto-created)")
        print(f"     URL: {incident_data['url']}")

        return incident_data

    @classmethod
    def update_incident_status(cls, incident_number, new_state, resolution_notes=""):
        state_names = {
            "1": "New", "2": "In Progress", "3": "On Hold",
            "6": "Resolved", "7": "Closed"
        }
        state_label = state_names.get(str(new_state), "Unknown")

        if SERVICENOW_CONFIG["enabled"]:
            try:
                import requests
                incident = cls._find_incident(incident_number)
                if not incident:
                    logger.error(f"ServiceNow incident {incident_number} not found locally.")
                    return None

                url = (
                    f"{SERVICENOW_CONFIG['instance_url']}"
                    f"{SERVICENOW_CONFIG['api_endpoint']}/{incident['sys_id']}"
                )
                payload = {"state": str(new_state)}
                if resolution_notes:
                    payload["close_notes"] = resolution_notes
                    payload["close_code"] = "Solved (Permanently)"

                headers = {"Content-Type": "application/json", "Accept": "application/json"}
                auth = (SERVICENOW_CONFIG["username"], SERVICENOW_CONFIG["password"])

                response = requests.patch(url, json=payload, headers=headers, auth=auth, timeout=30)
                response.raise_for_status()
                logger.info(f"[SERVICENOW] {incident_number} updated to: {state_label}")
                return {"status": "updated", "new_state": state_label}

            except Exception as e:
                logger.error(f"ServiceNow update error: {e}")
                return {"error": str(e)}
        else:
            logger.info(
                f"[SERVICENOW] Incident {incident_number} updated to: {state_label}"
            )
            if resolution_notes:
                logger.info(f"[SERVICENOW] Resolution Notes: {resolution_notes}")

            print(f"  [SERVICENOW] {incident_number} -> {state_label}")
            return {"status": "updated (simulated)", "new_state": state_label}

    @classmethod
    def resolve_incident(cls, incident_number, resolution_notes="Issue resolved."):
        return cls.update_incident_status(incident_number, "6", resolution_notes)

    @classmethod
    def _find_incident(cls, incident_number):
        for inc in cls._incidents:
            if inc.get("incident_number") == incident_number:
                return inc
        return None

    @classmethod
    def get_all_incidents(cls):
        return cls._incidents
