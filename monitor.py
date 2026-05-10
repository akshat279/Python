import psutil
from utils import logger, print_header, print_separator

CPU_THRESHOLD = 90
RAM_THRESHOLD = 95
DISK_FREE_THRESHOLD = 10


class Monitor:

    @staticmethod
    def get_cpu_usage():
        try:
            usage = psutil.cpu_percent(interval=1)
            return round(usage, 1)
        except Exception as e:
            logger.error(f"Error reading CPU usage: {e}")
            return 0.0

    @staticmethod
    def get_ram_usage():
        try:
            memory = psutil.virtual_memory()
            return round(memory.percent, 1)
        except Exception as e:
            logger.error(f"Error reading RAM usage: {e}")
            return 0.0

    @staticmethod
    def get_disk_usage():
        try:
            disk = psutil.disk_usage("/")
            return {
                "total_gb": round(disk.total / (1024 ** 3), 2),
                "used_gb": round(disk.used / (1024 ** 3), 2),
                "free_gb": round(disk.free / (1024 ** 3), 2),
                "percent_used": round(disk.percent, 1),
                "percent_free": round(100 - disk.percent, 1),
            }
        except Exception as e:
            logger.error(f"Error reading Disk usage: {e}")
            return {
                "total_gb": 0, "used_gb": 0, "free_gb": 0,
                "percent_used": 0, "percent_free": 100,
            }

    @staticmethod
    def get_system_health():
        cpu = Monitor.get_cpu_usage()
        ram = Monitor.get_ram_usage()
        disk = Monitor.get_disk_usage()

        return {
            "cpu_percent": cpu,
            "ram_percent": ram,
            "disk_total_gb": disk["total_gb"],
            "disk_used_gb": disk["used_gb"],
            "disk_free_gb": disk["free_gb"],
            "disk_percent_used": disk["percent_used"],
            "disk_percent_free": disk["percent_free"],
        }

    @staticmethod
    def check_thresholds(ticket_manager=None):
        alerts = []
        health = Monitor.get_system_health()

        if health["cpu_percent"] > CPU_THRESHOLD:
            msg = f"CPU usage critical: {health['cpu_percent']}% (threshold: {CPU_THRESHOLD}%)"
            alerts.append(msg)
            logger.critical(msg)

            if ticket_manager:
                ticket_manager.create_system_ticket(
                    issue_description=f"ALERT: CPU usage at {health['cpu_percent']}% - exceeds {CPU_THRESHOLD}% threshold.",
                    category="High CPU Usage"
                )

        if health["ram_percent"] > RAM_THRESHOLD:
            msg = f"RAM usage critical: {health['ram_percent']}% (threshold: {RAM_THRESHOLD}%)"
            alerts.append(msg)
            logger.critical(msg)

            if ticket_manager:
                ticket_manager.create_system_ticket(
                    issue_description=f"ALERT: RAM usage at {health['ram_percent']}% - exceeds {RAM_THRESHOLD}% threshold.",
                    category="High RAM Usage"
                )

        if health["disk_percent_free"] < DISK_FREE_THRESHOLD:
            msg = f"Disk space low: {health['disk_percent_free']}% free (threshold: {DISK_FREE_THRESHOLD}%)"
            alerts.append(msg)
            logger.critical(msg)

            if ticket_manager:
                ticket_manager.create_system_ticket(
                    issue_description=f"ALERT: Disk space critically low - only {health['disk_free_gb']} GB free ({health['disk_percent_free']}%).",
                    category="Disk Space Full"
                )

        return alerts

    @staticmethod
    def display_health_dashboard():
        health = Monitor.get_system_health()

        def status_icon(value, warn_threshold, crit_threshold, invert=False):
            if invert:
                if value < crit_threshold:
                    return "CRITICAL"
                elif value < warn_threshold:
                    return "WARNING"
                else:
                    return "NORMAL"
            else:
                if value > crit_threshold:
                    return "CRITICAL"
                elif value > warn_threshold:
                    return "WARNING"
                else:
                    return "NORMAL"

        cpu_status = status_icon(health["cpu_percent"], 70, CPU_THRESHOLD)
        ram_status = status_icon(health["ram_percent"], 80, RAM_THRESHOLD)
        disk_status = status_icon(health["disk_percent_free"], 20, DISK_FREE_THRESHOLD, invert=True)

        def progress_bar(percent, width=30):
            filled = int(width * percent / 100)
            bar = "#" * filled + "-" * (width - filled)
            return f"[{bar}]"

        print_header("SYSTEM HEALTH DASHBOARD")
        print()
        print(f"  CPU Usage    : {progress_bar(health['cpu_percent'])} {health['cpu_percent']:5.1f}%  {cpu_status}")
        print(f"  RAM Usage    : {progress_bar(health['ram_percent'])} {health['ram_percent']:5.1f}%  {ram_status}")
        print(f"  Disk Used    : {progress_bar(health['disk_percent_used'])} {health['disk_percent_used']:5.1f}%  {disk_status}")
        print()
        print(f"  Disk Total   : {health['disk_total_gb']} GB")
        print(f"  Disk Used    : {health['disk_used_gb']} GB")
        print(f"  Disk Free    : {health['disk_free_gb']} GB")
        print_separator("-")
