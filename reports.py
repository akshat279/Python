from datetime import datetime, timedelta
from collections import Counter
from tabulate import tabulate
from utils import logger, print_header, print_separator


class ReportGenerator:

    @staticmethod
    def daily_summary(tickets):
        today = datetime.now().date()

        today_tickets = [
            t for t in tickets
            if t.get_created_at().date() == today
        ]

        total = len(today_tickets)
        open_count = sum(1 for t in today_tickets if t.get_status() == "Open")
        in_progress = sum(1 for t in today_tickets if t.get_status() == "In Progress")
        closed = sum(1 for t in today_tickets if t.get_status() == "Closed")
        high_priority = sum(1 for t in today_tickets if t.get_priority() in ["P1", "P2"])

        from tickets import IncidentTicket
        sla_breached = sum(
            1 for t in today_tickets
            if isinstance(t, IncidentTicket) and t.check_sla()
        )

        all_open = sum(1 for t in tickets if t.get_status() == "Open")
        all_in_progress = sum(1 for t in tickets if t.get_status() == "In Progress")
        all_sla_breached = sum(
            1 for t in tickets
            if isinstance(t, IncidentTicket) and t.get_status() != "Closed" and t.check_sla()
        )

        print_header(f"DAILY SUMMARY REPORT - {today.strftime('%B %d, %Y')}")
        print()

        today_data = [
            ["Total Tickets Raised Today", total],
            ["Open", open_count],
            ["In Progress", in_progress],
            ["Closed", closed],
            ["High Priority (P1/P2)", high_priority],
            ["SLA Breached (Today)", sla_breached],
        ]

        print("  Today's Tickets:")
        print(tabulate(today_data, headers=["Metric", "Count"],
                        tablefmt="fancy_grid", colalign=("left", "center")))
        print()

        overall_data = [
            ["Total Tickets in System", len(tickets)],
            ["Currently Open", all_open],
            ["Currently In Progress", all_in_progress],
            ["SLA Breached (All Open)", all_sla_breached],
        ]

        print("  Overall System Status:")
        print(tabulate(overall_data, headers=["Metric", "Count"],
                        tablefmt="fancy_grid", colalign=("left", "center")))

        print_separator("-")
        logger.info("Daily Summary Report generated.")

    @staticmethod
    def monthly_trend(tickets):
        now = datetime.now()
        current_month = now.month
        current_year = now.year

        month_tickets = [
            t for t in tickets
            if t.get_created_at().month == current_month
            and t.get_created_at().year == current_year
        ]

        if not month_tickets:
            print_header(f"MONTHLY TREND REPORT - {now.strftime('%B %Y')}")
            print("\n  No tickets found for this month.\n")
            print_separator("-")
            return

        categories = [t.get_category() for t in month_tickets]
        category_counts = Counter(categories)
        most_common_category, most_common_count = category_counts.most_common(1)[0]

        closed_tickets = [
            t for t in month_tickets
            if t.get_status() == "Closed" and t.get_closed_at()
        ]

        if closed_tickets:
            total_resolution_time = sum(
                (t.get_closed_at() - t.get_created_at()).total_seconds()
                for t in closed_tickets
            )
            avg_resolution_seconds = total_resolution_time / len(closed_tickets)
            avg_hours = avg_resolution_seconds / 3600
            if avg_hours < 1:
                avg_resolution_str = f"{avg_resolution_seconds / 60:.0f} minutes"
            else:
                avg_resolution_str = f"{avg_hours:.1f} hours"
        else:
            avg_resolution_str = "N/A (no closed tickets)"

        departments = [t.get_department() for t in month_tickets]
        dept_counts = Counter(departments)
        top_department, top_dept_count = dept_counts.most_common(1)[0]

        priority_counts = Counter(t.get_priority() for t in month_tickets)
        status_counts = Counter(t.get_status() for t in month_tickets)

        print_header(f"MONTHLY TREND REPORT - {now.strftime('%B %Y')}")
        print()

        summary_data = [
            ["Total Tickets This Month", len(month_tickets)],
            ["Most Common Issue", f"{most_common_category} ({most_common_count} tickets)"],
            ["Avg Resolution Time", avg_resolution_str],
            ["Department with Most Issues", f"{top_department} ({top_dept_count} tickets)"],
        ]

        print("  Key Metrics:")
        print(tabulate(summary_data, headers=["Metric", "Value"],
                        tablefmt="fancy_grid", colalign=("left", "left")))
        print()

        priority_data = [[p, priority_counts.get(p, 0)] for p in ["P1", "P2", "P3", "P4"]]
        print("  Priority Distribution:")
        print(tabulate(priority_data, headers=["Priority", "Count"],
                        tablefmt="fancy_grid", colalign=("center", "center")))
        print()

        status_data = [[s, status_counts.get(s, 0)] for s in ["Open", "In Progress", "Closed"]]
        print("  Status Distribution:")
        print(tabulate(status_data, headers=["Status", "Count"],
                        tablefmt="fancy_grid", colalign=("left", "center")))
        print()

        print("  Top Issue Categories:")
        cat_data = category_counts.most_common(5)
        print(tabulate(cat_data, headers=["Category", "Count"],
                        tablefmt="fancy_grid", colalign=("left", "center")))

        print_separator("-")
        logger.info("Monthly Trend Report generated.")

    @staticmethod
    def sla_report(tickets):
        from tickets import IncidentTicket

        incidents = [t for t in tickets if isinstance(t, IncidentTicket)]

        if not incidents:
            print_header("SLA & ESCALATION REPORT")
            print("\n  No incident tickets found.\n")
            print_separator("-")
            return

        print_header("SLA & ESCALATION REPORT")
        print()

        table_data = []
        breached_count = 0
        escalated_count = 0

        for t in incidents:
            is_breached = t.check_sla()
            is_escalated = t.check_escalation()

            if is_breached:
                breached_count += 1
            if is_escalated:
                escalated_count += 1

            elapsed = t.time_since_creation()
            sla_limit = t.get_sla_time(t.get_priority())

            sla_status = "BREACHED" if is_breached else "OK"
            esc_status = "YES" if is_escalated else "-"

            table_data.append([
                t.get_ticket_id(),
                t.get_priority(),
                t.get_status(),
                f"{elapsed:.1f}h",
                f"{sla_limit}h",
                sla_status,
                esc_status,
            ])

        print(tabulate(
            table_data,
            headers=["Ticket ID", "Priority", "Status", "Elapsed", "SLA Limit", "SLA", "Escalated"],
            tablefmt="fancy_grid",
            colalign=("left", "center", "center", "right", "right", "center", "center"),
        ))
        print()
        print(f"  Total Incidents: {len(incidents)}  |  SLA Breached: {breached_count}  |  Escalated: {escalated_count}")
        print_separator("-")

        if breached_count > 0:
            logger.warning(f"SLA Report: {breached_count} tickets have breached SLA.")
        if escalated_count > 0:
            logger.warning(f"SLA Report: {escalated_count} tickets require escalation.")
