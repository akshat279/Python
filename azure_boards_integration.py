import json
from datetime import datetime
from utils import logger

AZURE_CONFIG = {
    "organization": "your-organization",
    "project": "IT-Support",
    "base_url": "https://dev.azure.com",
    "api_version": "7.0",
    "personal_access_token": "",
    "enabled": False,
}

WORK_ITEM_TYPES = {
    "bug": "Bug",
    "task": "Task",
    "issue": "Issue",
    "feature": "Feature",
}

AZURE_PRIORITY_MAP = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}
AZURE_SEVERITY_MAP = {"P1": "1 - Critical", "P2": "2 - High", "P3": "3 - Medium", "P4": "4 - Low"}


class AzureBoardsIntegration:

    _work_items = []
    _next_sim_id = 101
    _current_sprint = "Sprint 1"

    @classmethod
    def create_work_item(cls, ticket_id, title, description, priority,
                         work_item_type="Task", assigned_to=""):
        payload = [
            {"op": "add", "path": "/fields/System.Title",
             "value": f"[{ticket_id}] {title}"},
            {"op": "add", "path": "/fields/System.Description",
             "value": description},
            {"op": "add", "path": "/fields/Microsoft.VSTS.Common.Priority",
             "value": AZURE_PRIORITY_MAP.get(priority, 3)},
            {"op": "add", "path": "/fields/System.IterationPath",
             "value": f"{AZURE_CONFIG['project']}\\{cls._current_sprint}"},
            {"op": "add", "path": "/fields/System.Tags",
             "value": f"auto-created; it-service-desk; {ticket_id}"},
        ]

        if assigned_to:
            payload.append(
                {"op": "add", "path": "/fields/System.AssignedTo", "value": assigned_to}
            )

        if AZURE_CONFIG["enabled"]:
            return cls._create_real_work_item(payload, work_item_type)
        else:
            return cls._simulate_work_item(payload, ticket_id, priority, work_item_type, title)

    @classmethod
    def _create_real_work_item(cls, payload, work_item_type):
        try:
            import requests
            import base64

            org = AZURE_CONFIG["organization"]
            project = AZURE_CONFIG["project"]
            api_ver = AZURE_CONFIG["api_version"]
            url = (
                f"{AZURE_CONFIG['base_url']}/{org}/{project}"
                f"/_apis/wit/workitems/${work_item_type}?api-version={api_ver}"
            )

            pat = AZURE_CONFIG["personal_access_token"]
            auth_string = base64.b64encode(f":{pat}".encode()).decode()
            headers = {
                "Content-Type": "application/json-patch+json",
                "Authorization": f"Basic {auth_string}",
            }

            response = requests.post(url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            result = response.json()

            item_data = {
                "work_item_id": result.get("id"),
                "type": work_item_type,
                "state": "New",
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "url": result.get("_links", {}).get("html", {}).get("href", ""),
            }
            cls._work_items.append(item_data)
            logger.info(f"Azure Boards Work Item Created: #{item_data['work_item_id']}")
            return item_data

        except Exception as e:
            logger.error(f"Azure DevOps API Error: {e}")
            return {"error": str(e)}

    @classmethod
    def _simulate_work_item(cls, payload, ticket_id, priority, work_item_type, title):
        sim_id = cls._next_sim_id
        cls._next_sim_id += 1

        org = AZURE_CONFIG["organization"]
        project = AZURE_CONFIG["project"]

        item_data = {
            "work_item_id": sim_id,
            "type": work_item_type,
            "title": title,
            "state": "New",
            "priority": AZURE_PRIORITY_MAP.get(priority, 3),
            "sprint": cls._current_sprint,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "linked_ticket": ticket_id,
            "url": f"https://dev.azure.com/{org}/{project}/_workitems/edit/{sim_id}",
            "simulation": True,
        }
        cls._work_items.append(item_data)

        logger.info(
            f"[AZURE BOARDS] Work Item #{sim_id} ({work_item_type}) created | "
            f"Sprint: {cls._current_sprint} | Linked to: {ticket_id}"
        )
        print(f"  [AZURE BOARDS] Work Item #{sim_id} ({work_item_type})")
        print(f"     Sprint: {cls._current_sprint}")
        print(f"     URL: {item_data['url']}")
        return item_data

    @classmethod
    def update_work_item_state(cls, work_item_id, new_state):
        if AZURE_CONFIG["enabled"]:
            try:
                import requests, base64
                org = AZURE_CONFIG["organization"]
                project = AZURE_CONFIG["project"]
                api_ver = AZURE_CONFIG["api_version"]
                url = (
                    f"{AZURE_CONFIG['base_url']}/{org}/{project}"
                    f"/_apis/wit/workitems/{work_item_id}?api-version={api_ver}"
                )
                payload = [{"op": "replace", "path": "/fields/System.State", "value": new_state}]
                pat = AZURE_CONFIG["personal_access_token"]
                auth_string = base64.b64encode(f":{pat}".encode()).decode()
                headers = {
                    "Content-Type": "application/json-patch+json",
                    "Authorization": f"Basic {auth_string}",
                }
                response = requests.patch(url, json=payload, headers=headers, timeout=30)
                response.raise_for_status()
                logger.info(f"[AZURE BOARDS] #{work_item_id} -> {new_state}")
                return {"status": "updated", "new_state": new_state}
            except Exception as e:
                logger.error(f"Azure Boards update error: {e}")
                return {"error": str(e)}
        else:
            logger.info(f"[AZURE BOARDS] Work Item #{work_item_id} -> {new_state}")
            print(f"  [AZURE BOARDS] #{work_item_id} -> {new_state}")
            for item in cls._work_items:
                if item.get("work_item_id") == work_item_id:
                    item["state"] = new_state
            return {"status": "updated (simulated)", "new_state": new_state}

    @classmethod
    def get_sprint_summary(cls):
        items = [i for i in cls._work_items if i.get("sprint") == cls._current_sprint]
        new = sum(1 for i in items if i.get("state") == "New")
        active = sum(1 for i in items if i.get("state") == "Active")
        resolved = sum(1 for i in items if i.get("state") == "Resolved")
        closed = sum(1 for i in items if i.get("state") == "Closed")
        return {
            "sprint": cls._current_sprint,
            "total": len(items),
            "new": new, "active": active,
            "resolved": resolved, "closed": closed,
            "items": items,
        }

    @classmethod
    def get_all_work_items(cls):
        return cls._work_items
