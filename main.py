import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tickets import TicketManager, IncidentTicket
from monitor import Monitor
from reports import ReportGenerator
from utils import (
    logger, print_header, print_separator,
    validate_non_empty, backup_tickets_to_csv
)
from tabulate import tabulate


def display_menu():
    print()
    print_separator("=")
    print("  SMART IT SERVICE DESK - TechNova Solutions")
    print_separator("=")
    print()
    print("  +--- Ticket Management --------------------+")
    print("  |  1.  Create Incident Ticket              |")
    print("  |  2.  Create Service Request              |")
    print("  |  3.  View All Tickets                    |")
    print("  |  4.  Search Ticket by ID                 |")
    print("  |  5.  Update Ticket Status                |")
    print("  |  6.  Close Ticket                        |")
    print("  |  7.  Delete Ticket                       |")
    print("  +--- Monitoring & SLA ---------------------+")
    print("  |  8.  System Health Check                 |")
    print("  |  9.  SLA & Escalation Report             |")
    print("  +--- Reports ------------------------------+")
    print("  |  10. Daily Summary Report                |")
    print("  |  11. Monthly Trend Report                |")
    print("  +--- ITIL Operations ----------------------+")
    print("  |  12. Create Change Request               |")
    print("  +--- Data Management ----------------------+")
    print("  |  13. Backup Tickets to CSV               |")
    print("  |  0.  Exit                                |")
    print("  +------------------------------------------+")
    print()


def handle_create_incident(manager):
    print_header("CREATE INCIDENT TICKET")

    try:
        name = validate_non_empty(input("  Employee Name   : "), "Employee Name")
        department = validate_non_empty(input("  Department      : "), "Department")
        description = validate_non_empty(input("  Issue Description: "), "Issue Description")

        print("\n  Suggested Categories:")
        categories = [
            "Server Down", "Internet Down", "Laptop Slow", "Password Reset",
            "Printer Issue", "Outlook Issue", "Disk Space Full",
            "High CPU Usage", "Application Crash", "Other"
        ]
        for i, cat in enumerate(categories, 1):
            print(f"    {i:2}. {cat}")

        cat_input = input("\n  Enter category number or custom name: ").strip()

        try:
            cat_index = int(cat_input) - 1
            if 0 <= cat_index < len(categories):
                category = categories[cat_index]
            else:
                category = cat_input
        except ValueError:
            category = validate_non_empty(cat_input, "Category")

        ticket = manager.create_incident_ticket(name, department, description, category)

        print(f"\n  Ticket created successfully!")
        print_separator("-")
        print(ticket)
        print_separator("-")

    except ValueError as e:
        print(f"\n  Error: {e}")
        logger.error(f"Ticket creation failed: {e}")


def handle_create_service_request(manager):
    print_header("CREATE SERVICE REQUEST")

    try:
        name = validate_non_empty(input("  Employee Name   : "), "Employee Name")
        department = validate_non_empty(input("  Department      : "), "Department")
        description = validate_non_empty(input("  Issue Description: "), "Issue Description")

        request_types = [
            "Password Reset", "Software Installation", "Access Request",
            "Equipment Request", "Account Creation", "Other"
        ]
        print("\n  Request Types:")
        for i, rt in enumerate(request_types, 1):
            print(f"    {i}. {rt}")

        rt_input = input("\n  Select request type (number): ").strip()
        try:
            rt_index = int(rt_input) - 1
            if 0 <= rt_index < len(request_types):
                request_type = request_types[rt_index]
            else:
                request_type = "Other"
        except ValueError:
            request_type = rt_input if rt_input else "Other"

        category = request_type
        ticket = manager.create_service_request(name, department, description,
                                                  category, request_type)

        print(f"\n  Service Request created successfully!")
        print_separator("-")
        print(ticket)
        print_separator("-")

    except ValueError as e:
        print(f"\n  Error: {e}")
        logger.error(f"Service Request creation failed: {e}")


def handle_view_all(manager):
    print_header("ALL TICKETS")

    tickets = manager.get_all_tickets()
    if not tickets:
        print("\n  No tickets found.\n")
        return

    table_data = []
    for t in tickets:
        table_data.append([
            t.get_ticket_id(),
            t.get_ticket_type(),
            t.get_priority(),
            t.get_status(),
            t.get_employee_name(),
            t.get_department(),
            t.get_category(),
            t.get_issue_description()[:40] + ("..." if len(t.get_issue_description()) > 40 else ""),
        ])

    print(tabulate(
        table_data,
        headers=["Ticket ID", "Type", "Priority", "Status", "Employee", "Dept", "Category", "Issue"],
        tablefmt="fancy_grid",
        maxcolwidths=[None, None, None, None, 15, 12, 15, 40],
    ))
    print(f"\n  Total: {len(tickets)} ticket(s)")
    print_separator("-")


def handle_search(manager):
    print_header("SEARCH TICKET")

    try:
        ticket_id = validate_non_empty(input("  Enter Ticket ID: "), "Ticket ID")
        ticket = manager.search_by_id(ticket_id)

        if ticket:
            print()
            print(ticket)
            print_separator("-")
        else:
            print(f"\n  Ticket '{ticket_id}' not found.")
            logger.warning(f"Search: Ticket ID '{ticket_id}' not found.")

    except ValueError as e:
        print(f"\n  Error: {e}")


def handle_update_status(manager):
    print_header("UPDATE TICKET STATUS")

    try:
        ticket_id = validate_non_empty(input("  Enter Ticket ID: "), "Ticket ID")

        print("\n  Available Statuses:")
        print("    1. Open")
        print("    2. In Progress")
        print("    3. Closed")

        status_map = {"1": "Open", "2": "In Progress", "3": "Closed"}
        choice = input("\n  Select new status (1-3): ").strip()

        new_status = status_map.get(choice)
        if not new_status:
            print("  Invalid selection.")
            return

        ticket = manager.update_ticket_status(ticket_id, new_status)
        print(f"\n  Ticket {ticket_id} updated to '{new_status}'.")
        print()
        print(ticket)
        print_separator("-")

    except ValueError as e:
        print(f"\n  Error: {e}")
        logger.error(f"Status update failed: {e}")


def handle_close_ticket(manager):
    print_header("CLOSE TICKET")

    try:
        ticket_id = validate_non_empty(input("  Enter Ticket ID: "), "Ticket ID")
        ticket = manager.close_ticket(ticket_id)
        print(f"\n  Ticket {ticket_id} has been closed.")
        print()
        print(ticket)
        print_separator("-")

    except ValueError as e:
        print(f"\n  Error: {e}")
        logger.error(f"Close ticket failed: {e}")


def handle_delete_ticket(manager):
    print_header("DELETE TICKET")

    try:
        ticket_id = validate_non_empty(input("  Enter Ticket ID: "), "Ticket ID")

        ticket = manager.search_by_id(ticket_id)
        if not ticket:
            print(f"\n  Ticket '{ticket_id}' not found.")
            return

        print()
        print(ticket)
        print()
        confirm = input("  Are you sure you want to delete? (yes/no): ").strip().lower()

        if confirm in ["yes", "y"]:
            manager.delete_ticket(ticket_id)
            print(f"\n  Ticket {ticket_id} deleted permanently.")
        else:
            print("\n  Deletion cancelled.")

    except ValueError as e:
        print(f"\n  Error: {e}")
        logger.error(f"Delete ticket failed: {e}")


def handle_system_health(manager):
    Monitor.display_health_dashboard()

    alerts = Monitor.check_thresholds(ticket_manager=manager)

    if alerts:
        print("\n  THRESHOLD ALERTS:")
        for alert in alerts:
            print(f"    {alert}")
        print("\n  High-priority tickets have been auto-created for each alert.")
    else:
        print("\n  All system metrics are within normal limits.")
    print_separator("-")


def handle_sla_report(manager):
    tickets = manager.get_all_tickets()
    ReportGenerator.sla_report(tickets)


def handle_daily_report(manager):
    tickets = manager.get_all_tickets()
    ReportGenerator.daily_summary(tickets)


def handle_monthly_report(manager):
    tickets = manager.get_all_tickets()
    ReportGenerator.monthly_trend(tickets)


def handle_change_request(manager):
    print_header("CREATE CHANGE REQUEST")

    try:
        name = validate_non_empty(input("  Requester Name  : "), "Requester Name")
        department = validate_non_empty(input("  Department      : "), "Department")
        description = validate_non_empty(input("  Change Description: "), "Description")
        category = validate_non_empty(input("  Category         : "), "Category")

        print("\n  Change Types:")
        print("    1. Standard  (low risk, pre-approved)")
        print("    2. Normal    (moderate risk, needs approval)")
        print("    3. Emergency (high risk, urgent)")

        type_map = {"1": "Standard", "2": "Normal", "3": "Emergency"}
        type_choice = input("\n  Select change type (1-3): ").strip()
        change_type = type_map.get(type_choice, "Standard")

        ticket = manager.create_change_request(name, department, description,
                                                 category, change_type)

        print(f"\n  Change Request created successfully!")
        print_separator("-")
        print(ticket)
        print_separator("-")

    except ValueError as e:
        print(f"\n  Error: {e}")
        logger.error(f"Change Request creation failed: {e}")


def handle_backup(manager):
    print_header("BACKUP TO CSV")
    data = manager.get_all_as_dicts()
    backup_tickets_to_csv(data)


def main():
    print()
    print_separator("=")
    print("  SMART IT SERVICE DESK - Initializing...")
    print_separator("=")

    try:
        manager = TicketManager()
        ticket_count = len(manager.get_all_tickets())
        logger.info(f"System started. {ticket_count} existing ticket(s) loaded.")
        print(f"  System ready. {ticket_count} existing ticket(s) loaded.")
    except Exception as e:
        logger.critical(f"Failed to initialize TicketManager: {e}")
        print(f"  Critical error during startup: {e}")
        return

    menu_actions = {
        "1": handle_create_incident,
        "2": handle_create_service_request,
        "3": handle_view_all,
        "4": handle_search,
        "5": handle_update_status,
        "6": handle_close_ticket,
        "7": handle_delete_ticket,
        "8": handle_system_health,
        "9": handle_sla_report,
        "10": handle_daily_report,
        "11": handle_monthly_report,
        "12": handle_change_request,
        "13": handle_backup,
    }

    while True:
        try:
            display_menu()
            choice = input("  Enter your choice (0-13): ").strip()

            if choice == "0":
                print("\n  Saving data before exit...")
                data = manager.get_all_as_dicts()
                backup_tickets_to_csv(data)
                logger.info("System shutdown - data saved and backed up.")
                print("  Thank you for using Smart IT Service Desk. Goodbye!\n")
                break

            handler = menu_actions.get(choice)
            if handler:
                handler(manager)
            else:
                print("  Invalid choice. Please enter a number between 0 and 13.")

        except ValueError as e:
            print(f"  Invalid input: {e}")
            logger.error(f"Invalid menu input: {e}")

        except KeyboardInterrupt:
            print("\n\n  Interrupted. Saving data...")
            data = manager.get_all_as_dicts()
            backup_tickets_to_csv(data)
            logger.info("System interrupted - emergency backup saved.")
            print("  Goodbye!\n")
            break

        except Exception as e:
            print(f"  Unexpected error: {e}")
            logger.error(f"Unexpected error in main loop: {e}")
            import traceback
            logger.debug(traceback.format_exc())


if __name__ == "__main__":
    main()
