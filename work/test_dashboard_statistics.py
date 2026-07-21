import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import email_automation


def workbook(path, statuses):
    wb = Workbook()
    ws = wb.active
    ws.append(["Email", "Status", "Sender_Email", "SentDate"])
    for index, status in enumerate(statuses):
        ws.append([f"user{index}@example.com", status, "sender@example.com", None])
    wb.save(path)
    wb.close()
    return path


class DashboardStatisticsTests(unittest.TestCase):
    def test_fetch_dashboard_statistics_uses_existing_base_url_and_endpoint(self):
        urls = []
        original_get = email_automation.TrackingSynchronizationService._http_get
        try:
            email_automation.TrackingSynchronizationService._http_get = staticmethod(lambda url: urls.append(url) or {"total_sent": 12})
            result = email_automation.fetch_dashboard_statistics()
        finally:
            email_automation.TrackingSynchronizationService._http_get = original_get

        self.assertEqual(result["total_sent"], 12)
        self.assertEqual(urls, [f"{email_automation.TRACKING_BASE_URL}/api/dashboard/statistics"])

    def test_dashboard_values_do_not_fall_back_to_excel_values(self):
        self.assertEqual(email_automation.dashboard_value(None, "total_sent"), "N/A")
        self.assertEqual(email_automation.dashboard_value({"total_sent": 9}, "total_sent"), 9)
        self.assertEqual(email_automation.dashboard_value({"total_sent": ""}, "total_sent"), "N/A")

    def test_dashboard_rate_format_accepts_numeric_or_percent_string(self):
        self.assertEqual(email_automation.dashboard_rate_value({"success_rate": 83.25}, "success_rate"), "83.2%")
        self.assertEqual(email_automation.dashboard_rate_value({"success_rate": "83.25%"}, "success_rate"), "83.25%")

    def test_pending_failed_from_one_configured_workbook(self):
        with tempfile.TemporaryDirectory() as temp:
            path = workbook(Path(temp) / "one.xlsx", ["Pending", "Pending", "Failed", "Sent"])
            with patch.object(email_automation, "load_schedules", return_value=[{"name": "One", "excel_file": str(path), "enabled": True}]), patch.object(email_automation, "load_config", return_value={"data_dir": "", "manual_excel_file": ""}):
                summary = email_automation.dashboard_excel_summary()

            self.assertEqual(summary["counts"]["pending"], 2)
            self.assertEqual(summary["counts"]["failed"], 1)
            self.assertEqual(summary["counts"]["total"], 4)

    def test_pending_failed_from_multiple_unique_enabled_workbooks(self):
        with tempfile.TemporaryDirectory() as temp:
            first = workbook(Path(temp) / "first.xlsx", ["Pending", "Failed", "Sent"])
            second = workbook(Path(temp) / "second.xlsx", ["Pending", "Pending", "Failed"])
            schedules = [
                {"name": "A", "excel_file": str(first), "enabled": True},
                {"name": "B", "excel_file": str(second), "enabled": True},
            ]
            with patch.object(email_automation, "load_schedules", return_value=schedules), patch.object(email_automation, "load_config", return_value={"data_dir": "", "manual_excel_file": ""}):
                summary = email_automation.dashboard_excel_summary()

            self.assertEqual(summary["counts"]["pending"], 3)
            self.assertEqual(summary["counts"]["failed"], 2)
            self.assertEqual(summary["counts"]["total"], 6)

    def test_pending_failed_ignores_duplicates_disabled_missing_and_empty_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            active = workbook(Path(temp) / "active.xlsx", ["Pending", "Failed"])
            duplicate = str(active)
            disabled = workbook(Path(temp) / "disabled.xlsx", ["Pending", "Pending", "Failed"])
            missing = Path(temp) / "missing.xlsx"
            schedules = [
                {"name": "Active", "excel_file": str(active), "enabled": True},
                {"name": "Duplicate", "excel_file": duplicate, "enabled": True},
                {"name": "Disabled", "excel_file": str(disabled), "enabled": False},
                {"name": "Missing", "excel_file": str(missing), "enabled": True},
                {"name": "Empty", "excel_file": "", "enabled": True},
            ]
            with patch.object(email_automation, "load_schedules", return_value=schedules), patch.object(email_automation, "load_config", return_value={"data_dir": "", "manual_excel_file": ""}):
                paths = email_automation.configured_dashboard_workbooks()
                summary = email_automation.dashboard_excel_summary()

            self.assertEqual(paths, [active])
            self.assertEqual(summary["counts"]["pending"], 1)
            self.assertEqual(summary["counts"]["failed"], 1)
            self.assertEqual(summary["counts"]["total"], 2)

    def test_manual_send_workbook_is_discovered_from_existing_config(self):
        with tempfile.TemporaryDirectory() as temp:
            manual = workbook(Path(temp) / "manual.xlsx", ["Pending", "Failed", "Failed"])
            with patch.object(email_automation, "load_schedules", return_value=[]), patch.object(email_automation, "load_config", return_value={"data_dir": "", "manual_excel_file": str(manual)}):
                paths = email_automation.configured_excel_workbooks()
                summary = email_automation.dashboard_excel_summary()

            self.assertEqual(paths, [manual])
            self.assertEqual(summary["counts"]["pending"], 0)
            self.assertEqual(summary["counts"]["failed"], 0)
            self.assertEqual(summary["counts"]["total"], 0)

    def test_dashboard_ignores_send_mail_now_workbook_when_schedules_exist(self):
        with tempfile.TemporaryDirectory() as temp:
            scheduled = workbook(Path(temp) / "scheduled.xlsx", ["Pending", "Failed", "Sent"])
            manual = workbook(Path(temp) / "manual.xlsx", ["Pending", "Pending", "Failed", "Failed"])
            schedules = [{"name": "Schedule", "excel_file": str(scheduled), "enabled": True}]
            with patch.object(email_automation, "load_schedules", return_value=schedules), patch.object(email_automation, "load_config", return_value={"data_dir": "", "manual_excel_file": str(manual)}):
                all_paths = email_automation.configured_excel_workbooks()
                dashboard_paths = email_automation.configured_dashboard_workbooks()
                summary = email_automation.dashboard_excel_summary()

            self.assertEqual(all_paths, [scheduled, manual])
            self.assertEqual(dashboard_paths, [scheduled])
            self.assertEqual(summary["counts"]["pending"], 1)
            self.assertEqual(summary["counts"]["failed"], 1)
            self.assertEqual(summary["counts"]["total"], 3)


if __name__ == "__main__":
    unittest.main()
