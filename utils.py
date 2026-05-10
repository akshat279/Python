import os
import json
import csv
import logging
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
TICKETS_FILE = os.path.join(DATA_DIR, "tickets.json")
LOG_FILE = os.path.join(DATA_DIR, "logs.txt")
BACKUP_FILE = os.path.join(DATA_DIR, "backup.csv")


def ensure_data_directory():
    try:
        if not os.path.exists(DATA_DIR):
            os.makedirs(DATA_DIR)
    except OSError as e:
        print(f"[Error] Could not create data directory: {e}")


class AppLogger:

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        ensure_data_directory()

        self._logger = logging.getLogger("ITServiceDesk")
        self._logger.setLevel(logging.DEBUG)

        if not self._logger.handlers:
            file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
            file_handler.setLevel(logging.DEBUG)
            file_format = logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S"
            )
            file_handler.setFormatter(file_format)
            self._logger.addHandler(file_handler)

            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            console_format = logging.Formatter("%(levelname)s: %(message)s")
            console_handler.setFormatter(console_format)
            self._logger.addHandler(console_handler)

        self._initialized = True

    def info(self, message):
        self._logger.info(message)

    def warning(self, message):
        self._logger.warning(message)

    def error(self, message):
        self._logger.error(message)

    def debug(self, message):
        self._logger.debug(message)

    def critical(self, message):
        self._logger.critical(message)


logger = AppLogger()


def load_tickets_from_json():
    ensure_data_directory()
    try:
        if not os.path.exists(TICKETS_FILE):
            logger.info("No existing tickets.json found — starting fresh.")
            return []

        with open(TICKETS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            logger.info(f"Loaded {len(data)} tickets from tickets.json")
            return data

    except FileNotFoundError:
        logger.warning("tickets.json not found — creating new file on save.")
        return []
    except json.JSONDecodeError as e:
        logger.error(f"Corrupt tickets.json: {e}. Starting with empty data.")
        return []
    except Exception as e:
        logger.error(f"Unexpected error loading tickets: {e}")
        return []


def save_tickets_to_json(tickets_data):
    ensure_data_directory()
    try:
        with open(TICKETS_FILE, "w", encoding="utf-8") as f:
            json.dump(tickets_data, f, indent=4, default=str)
        logger.debug(f"Saved {len(tickets_data)} tickets to tickets.json")
    except Exception as e:
        logger.error(f"Error saving tickets to JSON: {e}")


def backup_tickets_to_csv(tickets_data):
    ensure_data_directory()
    try:
        if not tickets_data:
            logger.warning("No tickets to back up.")
            print("No tickets available for backup.")
            return

        all_fields = []
        for ticket in tickets_data:
            for key in ticket.keys():
                if key not in all_fields:
                    all_fields.append(key)

        with open(BACKUP_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=all_fields, extrasaction="ignore")
            writer.writeheader()
            for ticket in tickets_data:
                writer.writerow(ticket)

        logger.info(f"Backup created: {len(tickets_data)} tickets exported to backup.csv")
        print(f"Backup successful - {len(tickets_data)} tickets saved to data/backup.csv")

    except Exception as e:
        logger.error(f"Error creating CSV backup: {e}")
        print(f"Backup failed: {e}")


def format_datetime(dt):
    if isinstance(dt, str):
        return dt
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def parse_datetime(dt_string):
    try:
        return datetime.strptime(dt_string, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return datetime.now()


def get_current_timestamp():
    return format_datetime(datetime.now())


def generate_ticket_id():
    now = datetime.now()
    date_part = now.strftime("%Y%m%d")
    seq_part = now.strftime("%H%M%S")[-4:]
    return f"TKT-{date_part}-{seq_part}"


def print_separator(char="=", length=70):
    print(char * length)


def print_header(title):
    print_separator()
    print(f"  {title}")
    print_separator()


def validate_non_empty(value, field_name):
    if not value or not value.strip():
        raise ValueError(f"{field_name} cannot be empty.")
    return value.strip()
