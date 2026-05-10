import json
from datetime import datetime
from utils import logger

JIRA_CONFIG = {
    "base_url": "https://your-org.atlassian.net",
    "api_endpoint": "/rest/api/3/issue",
    "email": "",
    "api_token": "",
    "project_key": "ITS",
    "enabled": False,
}

BUG_KEYWORDS = [
    "crash", "error", "bug", "exception", "not working", "broken",
    "fails", "failure", "server down", "server crash", "application crash",
    "system not logging", "login fail", "not responding", "blue screen",
    "data loss", "corrupt", "timeout", "hang", "freeze", "stuck",
    "500 error", "404 error", "memory leak",
]

BUG_CATEGORIES = [
    "Server Down", "Application Crash", "High CPU Usage",
    "High RAM Usage", "Disk Space Full",
]

JIRA_PRIORITY_MAP = {
    "P1": "Highest", "P2": "High", "P3": "Medium", "P4": "Low",
}


def is_bug(issue_description, category):
    desc_lower = issue_description.lower()
    for keyword in BUG_KEYWORDS:
        if keyword in desc_lower:
            return True
    if category in BUG_CATEGORIES:
        return True
    return False


class JiraIntegration:

    _tasks = []
    _next_sim_id = 1

    @classmethod
    def create_bug_task(cls, ticket_id, employee_name, department,
                        issue_description, category, priority):
        payload = {
            "fields": {
                "project": {"key": JIRA_CONFIG["project_key"]},
                "summary": f"[{ticket_id}] {category}: {issue_description[:80]}",
                "description": (
                    f"Bug Report from IT Service Desk\n\n"
                    f"Reporter: {employee_name} ({department})\n"
                    f"Category: {category}\n"
                    f"Internal Ticket: {ticket_id}\n\n"
                    f"Description:\n{issue_description}"
                ),
                "issuetype": {"name": "Bug"},
                "priority": {"name": JIRA_PRIORITY_MAP.get(priority, "Medium")},
                "labels": ["auto-created", "it-service-desk"],
            }
        }

        if JIRA_CONFIG["enabled"]:
            return cls._create_real_task(payload)
        else:
            return cls._simulate_task(payload, ticket_id, priority, category)

    @classmethod
    def _create_real_task(cls, payload):
        try:
            import requests
            from requests.auth import HTTPBasicAuth

            url = f"{JIRA_CONFIG['base_url']}{JIRA_CONFIG['api_endpoint']}"
            headers = {"Accept": "application/json", "Content-Type": "application/json"}
            auth = HTTPBasicAuth(JIRA_CONFIG["email"], JIRA_CONFIG["api_token"])

            response = requests.post(url, json=payload, headers=headers, auth=auth, timeout=30)
            response.raise_for_status()
            result = response.json()

            task_data = {
                "jira_key": result.get("key", "Unknown"),
                "jira_id": result.get("id", ""),
                "status": "To Do",
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "url": f"{JIRA_CONFIG['base_url']}/browse/{result.get('key', '')}",
            }
            cls._tasks.append(task_data)
            logger.info(f"Jira Bug Created: {task_data['jira_key']}")
            return task_data

        except Exception as e:
            logger.error(f"Jira API Error: {e}")
            return {"error": str(e), "jira_key": None}

    @classmethod
    def _simulate_task(cls, payload, ticket_id, priority, category):
        sim_key = f"{JIRA_CONFIG['project_key']}-{cls._next_sim_id}"
        cls._next_sim_id += 1

        task_data = {
            "jira_key": sim_key,
            "status": "To Do",
            "priority": JIRA_PRIORITY_MAP.get(priority, "Medium"),
            "category": category,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "linked_ticket": ticket_id,
            "url": f"https://your-org.atlassian.net/browse/{sim_key}",
            "simulation": True,
        }
        cls._tasks.append(task_data)

        logger.info(f"[JIRA] Bug Task Created: {sim_key} | Priority: {JIRA_PRIORITY_MAP.get(priority, 'Medium')} | Linked to: {ticket_id}")
        print(f"  [JIRA] Bug Task: {sim_key} (auto-created for developers)")
        print(f"     URL: {task_data['url']}")
        return task_data

    @classmethod
    def update_task_status(cls, jira_key, new_status):
        if JIRA_CONFIG["enabled"]:
            try:
                import requests
                from requests.auth import HTTPBasicAuth
                url = f"{JIRA_CONFIG['base_url']}/rest/api/3/issue/{jira_key}/transitions"
                transition_map = {"In Progress": "21", "Done": "31", "To Do": "11"}
                payload = {"transition": {"id": transition_map.get(new_status, "21")}}
                headers = {"Content-Type": "application/json"}
                auth = HTTPBasicAuth(JIRA_CONFIG["email"], JIRA_CONFIG["api_token"])
                response = requests.post(url, json=payload, headers=headers, auth=auth, timeout=30)
                response.raise_for_status()
                logger.info(f"[JIRA] {jira_key} -> {new_status}")
                return {"status": "updated", "new_status": new_status}
            except Exception as e:
                logger.error(f"Jira transition error: {e}")
                return {"error": str(e)}
        else:
            logger.info(f"[JIRA] Task {jira_key} -> {new_status}")
            print(f"  [JIRA] {jira_key} -> {new_status}")
            for task in cls._tasks:
                if task.get("jira_key") == jira_key:
                    task["status"] = new_status
            return {"status": "updated (simulated)", "new_status": new_status}

    @classmethod
    def mark_done(cls, jira_key):
        return cls.update_task_status(jira_key, "Done")

    @classmethod
    def get_all_tasks(cls):
        return cls._tasks
