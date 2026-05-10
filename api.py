import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, request, jsonify, render_template
from tickets import TicketManager
from servicenow_integration import ServiceNowIntegration
from jira_integration import JiraIntegration, is_bug
from azure_boards_integration import AzureBoardsIntegration
from utils import logger

app = Flask(__name__)
manager = TicketManager()


@app.route("/")
def index():
    return render_template("submit_ticket.html")


@app.route("/api/tickets", methods=["POST"])
def create_ticket():
    data = request.get_json()

    required_fields = ["employee_name", "department", "issue_description", "category"]
    for field in required_fields:
        if not data.get(field, "").strip():
            return jsonify({"error": f"'{field}' is required."}), 400

    employee_name = data["employee_name"].strip()
    department = data["department"].strip()
    issue_description = data["issue_description"].strip()
    category = data["category"].strip()
    ticket_type = data.get("ticket_type", "incident").strip().lower()

    try:
        if ticket_type == "service_request":
            request_type = data.get("request_type", category)
            ticket = manager.create_service_request(
                employee_name, department, issue_description, category, request_type
            )
        else:
            ticket = manager.create_incident_ticket(
                employee_name, department, issue_description, category
            )

        ticket_id = ticket.get_ticket_id()
        priority = ticket.get_priority()

        logger.info(f"[API] Ticket created: {ticket_id} | Type: {ticket_type}")

        snow_result = ServiceNowIntegration.create_incident(
            ticket_id, employee_name, department,
            issue_description, category, priority
        )

        jira_result = None
        if is_bug(issue_description, category):
            jira_result = JiraIntegration.create_bug_task(
                ticket_id, employee_name, department,
                issue_description, category, priority
            )
            logger.info(f"[API] Bug detected - Jira task created: {jira_result.get('jira_key')}")

        work_item_type = "Bug" if jira_result else "Task"
        azure_result = AzureBoardsIntegration.create_work_item(
            ticket_id=ticket_id,
            title=f"{category}: {issue_description[:60]}",
            description=f"Reported by {employee_name} ({department}).\n\n{issue_description}",
            priority=priority,
            work_item_type=work_item_type,
        )

        response = {
            "success": True,
            "message": "Ticket created and integrations triggered successfully.",
            "ticket": {
                "ticket_id": ticket_id,
                "type": ticket.get_ticket_type(),
                "priority": priority,
                "status": ticket.get_status(),
                "category": category,
            },
            "integrations": {
                "servicenow": {
                    "incident_number": snow_result.get("incident_number"),
                    "state": snow_result.get("state"),
                },
                "jira": {
                    "task_key": jira_result.get("jira_key") if jira_result else None,
                    "is_bug": jira_result is not None,
                },
                "azure_boards": {
                    "work_item_id": azure_result.get("work_item_id"),
                    "type": work_item_type,
                    "sprint": azure_result.get("sprint"),
                },
            },
        }
        return jsonify(response), 201

    except Exception as e:
        logger.error(f"[API] Ticket creation error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/tickets", methods=["GET"])
def list_tickets():
    status_filter = request.args.get("status")
    tickets = manager.get_all_tickets()

    if status_filter:
        tickets = [t for t in tickets if t.get_status().lower() == status_filter.lower()]

    ticket_list = []
    for t in tickets:
        ticket_list.append({
            "ticket_id": t.get_ticket_id(),
            "type": t.get_ticket_type(),
            "priority": t.get_priority(),
            "status": t.get_status(),
            "employee_name": t.get_employee_name(),
            "department": t.get_department(),
            "category": t.get_category(),
            "issue_description": t.get_issue_description(),
            "created_at": str(t.get_created_at()),
        })

    return jsonify({"count": len(ticket_list), "tickets": ticket_list}), 200


@app.route("/api/tickets/<ticket_id>", methods=["GET"])
def get_ticket(ticket_id):
    ticket = manager.search_by_id(ticket_id)
    if not ticket:
        return jsonify({"error": f"Ticket '{ticket_id}' not found."}), 404

    return jsonify({
        "ticket_id": ticket.get_ticket_id(),
        "type": ticket.get_ticket_type(),
        "priority": ticket.get_priority(),
        "status": ticket.get_status(),
        "employee_name": ticket.get_employee_name(),
        "department": ticket.get_department(),
        "category": ticket.get_category(),
        "issue_description": ticket.get_issue_description(),
        "created_at": str(ticket.get_created_at()),
        "updated_at": str(ticket.get_updated_at()),
    }), 200


@app.route("/api/tickets/<ticket_id>/status", methods=["PUT"])
def update_ticket_status(ticket_id):
    data = request.get_json()
    new_status = data.get("status", "").strip()

    if new_status not in ["Open", "In Progress", "Closed"]:
        return jsonify({"error": "Status must be 'Open', 'In Progress', or 'Closed'."}), 400

    try:
        ticket = manager.update_ticket_status(ticket_id, new_status)

        snow_incidents = ServiceNowIntegration.get_all_incidents()
        for inc in snow_incidents:
            if inc.get("linked_ticket") == ticket_id:
                snow_state = {"Open": "1", "In Progress": "2", "Closed": "7"}.get(new_status, "1")
                ServiceNowIntegration.update_incident_status(inc["incident_number"], snow_state)

        jira_tasks = JiraIntegration.get_all_tasks()
        for task in jira_tasks:
            if task.get("linked_ticket") == ticket_id:
                jira_status = {"Open": "To Do", "In Progress": "In Progress", "Closed": "Done"}.get(new_status)
                if jira_status:
                    JiraIntegration.update_task_status(task["jira_key"], jira_status)

        azure_items = AzureBoardsIntegration.get_all_work_items()
        for item in azure_items:
            if item.get("linked_ticket") == ticket_id:
                azure_state = {"Open": "New", "In Progress": "Active", "Closed": "Closed"}.get(new_status)
                if azure_state:
                    AzureBoardsIntegration.update_work_item_state(item["work_item_id"], azure_state)

        return jsonify({
            "success": True,
            "ticket_id": ticket_id,
            "new_status": new_status,
            "message": f"Ticket updated. ServiceNow, Jira, and Azure Boards synced.",
        }), 200

    except ValueError as e:
        return jsonify({"error": str(e)}), 404


@app.route("/api/integrations/status", methods=["GET"])
def integration_status():
    return jsonify({
        "servicenow": {
            "total_incidents": len(ServiceNowIntegration.get_all_incidents()),
            "incidents": ServiceNowIntegration.get_all_incidents(),
        },
        "jira": {
            "total_tasks": len(JiraIntegration.get_all_tasks()),
            "tasks": JiraIntegration.get_all_tasks(),
        },
        "azure_boards": {
            "sprint_summary": AzureBoardsIntegration.get_sprint_summary(),
            "work_items": AzureBoardsIntegration.get_all_work_items(),
        },
    }), 200


if __name__ == "__main__":
    logger.info("[API] Flask server starting on http://localhost:5000")
    print()
    print("  IT Ticket Management API")
    print("  -----------------------------------------")
    print("  Submit Ticket Form : http://localhost:5000")
    print("  API Endpoints      : http://localhost:5000/api/tickets")
    print("  Integration Status : http://localhost:5000/api/integrations/status")
    print("  -----------------------------------------")
    print()
    app.run(debug=True, port=5000)
