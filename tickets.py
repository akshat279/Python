from datetime import datetime, timedelta
from utils import (
    logger, generate_ticket_id, format_datetime, parse_datetime,
    get_current_timestamp, load_tickets_from_json, save_tickets_to_json
)

from servicenow_integration import ServiceNowIntegration
from jira_integration import JiraIntegration, is_bug
from azure_boards_integration import AzureBoardsIntegration


PRIORITY_RULES = {
    "P1": ["server down", "server crash", "server not responding", "system down"],
    "P2": ["internet down", "internet disconnected", "network down", "network issue", "no internet"],
    "P3": ["laptop slow", "slow", "high cpu", "high cpu usage", "performance", "lag", "hanging"],
    "P4": ["password reset", "password", "outlook", "printer", "email", "application crash",
           "disk space", "software install", "access request"],
}

SLA_TIMES = {
    "P1": 1.0,
    "P2": 4.0,
    "P3": 8.0,
    "P4": 24.0,
}

ESCALATION_THRESHOLDS = {
    "P1": 30,
    "P2": 120,
}


def auto_assign_priority(issue_description):
    issue_lower = issue_description.lower()

    for priority in ["P1", "P2", "P3", "P4"]:
        for keyword in PRIORITY_RULES[priority]:
            if keyword in issue_lower:
                logger.debug(f"Priority auto-assigned: {priority} (matched '{keyword}')")
                return priority

    logger.debug("No keyword match found - defaulting to P4")
    return "P4"


class Ticket:

    def __init__(self, employee_name, department, issue_description, category, priority=None):
        self._ticket_id = generate_ticket_id()
        self._employee_name = employee_name
        self._department = department
        self._issue_description = issue_description
        self._category = category
        self._priority = priority or auto_assign_priority(issue_description)
        self._status = "Open"
        self._created_at = datetime.now()
        self._updated_at = datetime.now()
        self._closed_at = None
        self._ticket_type = "General"

    def get_ticket_id(self):
        return self._ticket_id

    def get_employee_name(self):
        return self._employee_name

    def get_department(self):
        return self._department

    def get_issue_description(self):
        return self._issue_description

    def get_category(self):
        return self._category

    def get_priority(self):
        return self._priority

    def get_status(self):
        return self._status

    def get_created_at(self):
        return self._created_at

    def get_updated_at(self):
        return self._updated_at

    def get_closed_at(self):
        return self._closed_at

    def get_ticket_type(self):
        return self._ticket_type

    def set_ticket_id(self, ticket_id):
        self._ticket_id = ticket_id

    def set_status(self, new_status):
        self._status = new_status
        self._updated_at = datetime.now()

    def update_status(self, new_status):
        valid_statuses = ["Open", "In Progress", "Closed"]
        if new_status not in valid_statuses:
            raise ValueError(f"Invalid status. Choose from: {valid_statuses}")

        old_status = self._status
        self._status = new_status
        self._updated_at = datetime.now()

        if new_status == "Closed":
            self._closed_at = datetime.now()

        logger.info(f"Ticket {self._ticket_id} status: {old_status} -> {new_status}")

    def close_ticket(self):
        self._status = "Closed"
        self._closed_at = datetime.now()
        self._updated_at = datetime.now()
        logger.info(f"Ticket {self._ticket_id} closed.")

    def time_since_creation(self):
        elapsed = datetime.now() - self._created_at
        return elapsed.total_seconds() / 3600

    def to_dict(self):
        return {
            "ticket_id": self._ticket_id,
            "employee_name": self._employee_name,
            "department": self._department,
            "issue_description": self._issue_description,
            "category": self._category,
            "priority": self._priority,
            "status": self._status,
            "created_at": format_datetime(self._created_at),
            "updated_at": format_datetime(self._updated_at),
            "closed_at": format_datetime(self._closed_at) if self._closed_at else None,
            "ticket_type": self._ticket_type,
        }

    @classmethod
    def from_dict(cls, data):
        ticket_type = data.get("ticket_type", "General")

        if ticket_type == "Incident":
            ticket = IncidentTicket.__new__(IncidentTicket)
        elif ticket_type == "ServiceRequest":
            ticket = ServiceRequest.__new__(ServiceRequest)
        elif ticket_type == "ProblemRecord":
            ticket = ProblemRecord.__new__(ProblemRecord)
        elif ticket_type == "ChangeRequest":
            ticket = ChangeRequest.__new__(ChangeRequest)
        else:
            ticket = cls.__new__(cls)

        ticket._ticket_id = data.get("ticket_id", "")
        ticket._employee_name = data.get("employee_name", "")
        ticket._department = data.get("department", "")
        ticket._issue_description = data.get("issue_description", "")
        ticket._category = data.get("category", "")
        ticket._priority = data.get("priority", "P4")
        ticket._status = data.get("status", "Open")
        ticket._created_at = parse_datetime(data.get("created_at"))
        ticket._updated_at = parse_datetime(data.get("updated_at"))
        closed = data.get("closed_at")
        ticket._closed_at = parse_datetime(closed) if closed else None
        ticket._ticket_type = ticket_type

        if ticket_type == "Incident":
            ticket._sla_time_hours = data.get("sla_time_hours", SLA_TIMES.get(ticket._priority, 24))
            ticket._sla_breached = data.get("sla_breached", False)
            ticket._escalated = data.get("escalated", False)

        elif ticket_type == "ServiceRequest":
            ticket._request_type = data.get("request_type", "General")
            ticket._approval_status = data.get("approval_status", "Pending")

        elif ticket_type == "ProblemRecord":
            ticket._root_cause = data.get("root_cause", "Under Investigation")
            ticket._related_incidents = data.get("related_incidents", [])
            ticket._workaround = data.get("workaround", "")

        elif ticket_type == "ChangeRequest":
            ticket._change_type = data.get("change_type", "Standard")
            ticket._risk_level = data.get("risk_level", "Low")
            ticket._approval_status = data.get("approval_status", "Pending")
            ticket._implementation_plan = data.get("implementation_plan", "")

        return ticket

    def __str__(self):
        return (
            f"[{self._ticket_id}] {self._ticket_type} | "
            f"Priority: {self._priority} | Status: {self._status}\n"
            f"  Employee : {self._employee_name} ({self._department})\n"
            f"  Category : {self._category}\n"
            f"  Issue    : {self._issue_description}\n"
            f"  Created  : {format_datetime(self._created_at)}"
        )


class IncidentTicket(Ticket):

    def __init__(self, employee_name, department, issue_description, category, priority=None):
        super().__init__(employee_name, department, issue_description, category, priority)
        self._ticket_type = "Incident"
        self._sla_time_hours = SLA_TIMES.get(self._priority, 24.0)
        self._sla_breached = False
        self._escalated = False

    @staticmethod
    def get_sla_time(priority):
        return SLA_TIMES.get(priority, 24.0)

    def check_sla(self):
        if self._status == "Closed":
            return False

        elapsed_hours = self.time_since_creation()
        sla_limit = self._sla_time_hours

        if elapsed_hours > sla_limit:
            if not self._sla_breached:
                self._sla_breached = True
                logger.warning(
                    f"SLA BREACHED: Ticket {self._ticket_id} ({self._priority}) - "
                    f"Elapsed: {elapsed_hours:.2f}h, Limit: {sla_limit}h"
                )
            return True
        return False

    def check_escalation(self):
        if self._status == "Closed" or self._escalated:
            return False

        elapsed_minutes = self.time_since_creation() * 60
        threshold = ESCALATION_THRESHOLDS.get(self._priority)

        if threshold and elapsed_minutes > threshold:
            self._escalated = True
            logger.warning(
                f"ESCALATION: Ticket {self._ticket_id} ({self._priority}) - "
                f"Unresolved for {elapsed_minutes:.0f} minutes (threshold: {threshold} min)"
            )
            return True
        return False

    def to_dict(self):
        data = super().to_dict()
        data.update({
            "sla_time_hours": self._sla_time_hours,
            "sla_breached": self._sla_breached,
            "escalated": self._escalated,
        })
        return data

    def __str__(self):
        base = super().__str__()
        sla_status = "BREACHED" if self._sla_breached else "Within SLA"
        escalation = " | ESCALATED" if self._escalated else ""
        return f"{base}\n  SLA      : {sla_status} (Limit: {self._sla_time_hours}h){escalation}"


class ServiceRequest(Ticket):

    def __init__(self, employee_name, department, issue_description, category,
                 request_type="General", priority=None):
        super().__init__(employee_name, department, issue_description, category, priority)
        self._ticket_type = "ServiceRequest"
        self._request_type = request_type
        self._approval_status = "Pending"

    def approve(self):
        self._approval_status = "Approved"
        self._updated_at = datetime.now()
        logger.info(f"Service Request {self._ticket_id} approved.")

    def reject(self):
        self._approval_status = "Rejected"
        self._updated_at = datetime.now()
        logger.info(f"Service Request {self._ticket_id} rejected.")

    def to_dict(self):
        data = super().to_dict()
        data.update({
            "request_type": self._request_type,
            "approval_status": self._approval_status,
        })
        return data

    def __str__(self):
        base = super().__str__()
        return f"{base}\n  Request  : {self._request_type} | Approval: {self._approval_status}"


class ProblemRecord(Ticket):

    def __init__(self, employee_name, department, issue_description, category,
                 related_incidents=None, priority=None):
        super().__init__(employee_name, department, issue_description, category, priority)
        self._ticket_type = "ProblemRecord"
        self._root_cause = "Under Investigation"
        self._related_incidents = related_incidents or []
        self._workaround = ""

    def add_related_incident(self, ticket_id):
        if ticket_id not in self._related_incidents:
            self._related_incidents.append(ticket_id)
            logger.info(f"Incident {ticket_id} linked to Problem {self._ticket_id}")

    def set_root_cause(self, cause):
        self._root_cause = cause
        self._updated_at = datetime.now()
        logger.info(f"Root cause set for {self._ticket_id}: {cause}")

    def set_workaround(self, workaround):
        self._workaround = workaround
        self._updated_at = datetime.now()

    def to_dict(self):
        data = super().to_dict()
        data.update({
            "root_cause": self._root_cause,
            "related_incidents": self._related_incidents,
            "workaround": self._workaround,
        })
        return data

    def __str__(self):
        base = super().__str__()
        related = ", ".join(self._related_incidents) if self._related_incidents else "None"
        return (
            f"{base}\n  Root Cause: {self._root_cause}\n"
            f"  Related   : {related}\n"
            f"  Workaround: {self._workaround or 'N/A'}"
        )


class ChangeRequest(Ticket):

    def __init__(self, employee_name, department, issue_description, category,
                 change_type="Standard", risk_level="Low", priority=None):
        super().__init__(employee_name, department, issue_description, category, priority)
        self._ticket_type = "ChangeRequest"
        self._change_type = change_type
        self._risk_level = risk_level
        self._approval_status = "Pending"
        self._implementation_plan = ""

    def approve(self):
        self._approval_status = "Approved"
        self._updated_at = datetime.now()
        logger.info(f"Change Request {self._ticket_id} approved.")

    def reject(self):
        self._approval_status = "Rejected"
        self._updated_at = datetime.now()
        logger.info(f"Change Request {self._ticket_id} rejected.")

    def assess_risk(self):
        risk_map = {"Emergency": "High", "Normal": "Medium", "Standard": "Low"}
        self._risk_level = risk_map.get(self._change_type, "Low")
        logger.info(f"Change {self._ticket_id} risk assessed: {self._risk_level}")
        return self._risk_level

    def set_implementation_plan(self, plan):
        self._implementation_plan = plan
        self._updated_at = datetime.now()

    def to_dict(self):
        data = super().to_dict()
        data.update({
            "change_type": self._change_type,
            "risk_level": self._risk_level,
            "approval_status": self._approval_status,
            "implementation_plan": self._implementation_plan,
        })
        return data

    def __str__(self):
        base = super().__str__()
        return (
            f"{base}\n  Change Type: {self._change_type} | "
            f"Risk: {self._risk_level} | Approval: {self._approval_status}"
        )


class TicketManager:

    def __init__(self):
        self._tickets = []
        self._load_existing_tickets()

    def _load_existing_tickets(self):
        raw_data = load_tickets_from_json()
        self._tickets = [Ticket.from_dict(t) for t in raw_data]

    def _save_all(self):
        data = [t.to_dict() for t in self._tickets]
        save_tickets_to_json(data)

    def create_incident_ticket(self, employee_name, department, issue_description, category):
        ticket = IncidentTicket(employee_name, department, issue_description, category)
        self._tickets.append(ticket)
        self._save_all()
        logger.info(
            f"Ticket Created: {ticket.get_ticket_id()} | "
            f"Type: Incident | Priority: {ticket.get_priority()} | "
            f"Category: {category}"
        )

        self._trigger_integrations(
            ticket.get_ticket_id(), employee_name, department,
            issue_description, category, ticket.get_priority()
        )

        self._check_problem_threshold(category)
        return ticket

    def create_service_request(self, employee_name, department, issue_description,
                                category, request_type="General"):
        ticket = ServiceRequest(employee_name, department, issue_description,
                                 category, request_type)
        self._tickets.append(ticket)
        self._save_all()
        logger.info(
            f"Service Request Created: {ticket.get_ticket_id()} | Type: {request_type}"
        )

        self._trigger_integrations(
            ticket.get_ticket_id(), employee_name, department,
            issue_description, category, ticket.get_priority()
        )

        self._check_problem_threshold(category)
        return ticket

    def create_change_request(self, employee_name, department, issue_description,
                               category, change_type="Standard"):
        ticket = ChangeRequest(employee_name, department, issue_description,
                                category, change_type)
        ticket.assess_risk()
        self._tickets.append(ticket)
        self._save_all()
        logger.info(f"Change Request Created: {ticket.get_ticket_id()}")
        return ticket

    def create_system_ticket(self, issue_description, category):
        ticket = IncidentTicket(
            employee_name="System Monitor",
            department="IT Infrastructure",
            issue_description=issue_description,
            category=category,
            priority="P1"
        )
        self._tickets.append(ticket)
        self._save_all()
        logger.critical(
            f"AUTO-GENERATED TICKET: {ticket.get_ticket_id()} | {issue_description}"
        )

        self._trigger_integrations(
            ticket.get_ticket_id(), "System Monitor", "IT Infrastructure",
            issue_description, category, "P1"
        )

        return ticket

    def _trigger_integrations(self, ticket_id, employee_name, department,
                              issue_description, category, priority):
        try:
            ServiceNowIntegration.create_incident(
                ticket_id, employee_name, department,
                issue_description, category, priority
            )

            if is_bug(issue_description, category):
                JiraIntegration.create_bug_task(
                    ticket_id, employee_name, department,
                    issue_description, category, priority
                )
                work_item_type = "Bug"
            else:
                work_item_type = "Task"

            AzureBoardsIntegration.create_work_item(
                ticket_id=ticket_id,
                title=f"{category}: {issue_description[:60]}",
                description=(
                    f"Reported by {employee_name} ({department}).\n\n"
                    f"{issue_description}"
                ),
                priority=priority,
                work_item_type=work_item_type,
            )

        except Exception as e:
            logger.error(f"Integration error for {ticket_id}: {e}")

    def get_all_tickets(self):
        return self._tickets

    def search_by_id(self, ticket_id):
        for t in self._tickets:
            if t.get_ticket_id() == ticket_id:
                return t
        return None

    def get_tickets_by_status(self, status):
        return [t for t in self._tickets if t.get_status() == status]

    def get_tickets_by_priority(self, priority):
        return [t for t in self._tickets if t.get_priority() == priority]

    def update_ticket_status(self, ticket_id, new_status):
        ticket = self.search_by_id(ticket_id)
        if not ticket:
            raise ValueError(f"Ticket {ticket_id} not found.")
        ticket.update_status(new_status)
        self._save_all()
        return ticket

    def close_ticket(self, ticket_id):
        ticket = self.search_by_id(ticket_id)
        if not ticket:
            raise ValueError(f"Ticket {ticket_id} not found.")
        ticket.close_ticket()
        self._save_all()
        return ticket

    def delete_ticket(self, ticket_id):
        ticket = self.search_by_id(ticket_id)
        if not ticket:
            raise ValueError(f"Ticket {ticket_id} not found.")
        self._tickets.remove(ticket)
        self._save_all()
        logger.info(f"Ticket Deleted: {ticket_id}")
        return True

    def check_all_sla(self):
        breached = []
        escalated = []

        for ticket in self._tickets:
            if isinstance(ticket, IncidentTicket) and ticket.get_status() != "Closed":
                if ticket.check_sla():
                    breached.append(ticket)
                if ticket.check_escalation():
                    escalated.append(ticket)

        self._save_all()
        return breached, escalated

    def _check_problem_threshold(self, category):
        category_tickets = [
            t for t in self._tickets
            if t.get_category().lower() == category.lower()
            and t.get_ticket_type() != "ProblemRecord"
        ]

        if len(category_tickets) >= 5:
            existing_problems = [
                t for t in self._tickets
                if isinstance(t, ProblemRecord)
                and t.get_category().lower() == category.lower()
            ]

            if not existing_problems:
                related_ids = [t.get_ticket_id() for t in category_tickets]
                problem = ProblemRecord(
                    employee_name="System (Auto-Generated)",
                    department="IT Support",
                    issue_description=f"Recurring issue detected: '{category}' reported {len(category_tickets)} times.",
                    category=category,
                    related_incidents=related_ids,
                    priority="P2"
                )
                self._tickets.append(problem)
                self._save_all()
                logger.warning(
                    f"PROBLEM RECORD AUTO-CREATED: {problem.get_ticket_id()} - "
                    f"'{category}' has {len(category_tickets)} occurrences."
                )
                print(f"\n  PROBLEM DETECTED: '{category}' reported {len(category_tickets)} times!")
                print(f"   Problem Record {problem.get_ticket_id()} created automatically.\n")

    def get_all_as_dicts(self):
        return [t.to_dict() for t in self._tickets]
