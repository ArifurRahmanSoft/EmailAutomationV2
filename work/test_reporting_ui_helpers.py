import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import email_automation


class ReportingUiHelperTests(unittest.TestCase):
    def test_report_api_url_omits_all_and_empty_filters(self):
        url = email_automation.report_api_url(
            "/api/report",
            {
                "page": 1,
                "page_size": 20,
                "sender_email": "All",
                "project_name": "",
                "is_reply": "Yes",
            },
        )

        self.assertEqual(
            url,
            f"{email_automation.TRACKING_BASE_URL}/api/report?page=1&page_size=20&is_reply=Yes",
        )

    def test_fetch_report_page_uses_existing_http_helper_and_pagination(self):
        urls = []
        original_get = email_automation.TrackingSynchronizationService._http_get
        try:
            email_automation.TrackingSynchronizationService._http_get = staticmethod(lambda url: urls.append(url) or {"records": []})
            result = email_automation.fetch_report_page(3, 20, {"is_bounce": "No"})
        finally:
            email_automation.TrackingSynchronizationService._http_get = original_get

        self.assertEqual(result, {"records": []})
        self.assertEqual(urls, [f"{email_automation.TRACKING_BASE_URL}/api/report?page=3&page_size=20&is_bounce=No"])

    def test_report_payload_helpers_accept_common_response_shapes(self):
        payload = {"data": [{"sender_mail": "a@example.com"}], "total_records": "42"}

        self.assertEqual(email_automation.report_list_from_payload(payload), [{"sender_mail": "a@example.com"}])
        self.assertEqual(email_automation.report_total_from_payload(payload), 42)

    def test_report_filter_options_include_all(self):
        payload = {"sender_emails": ["a@example.com"], "project_names": ["PowerSoft"]}

        self.assertEqual(email_automation.report_option_values(payload, "sender_emails"), ["All", "a@example.com"])
        self.assertEqual(email_automation.report_option_values(payload, "project_names"), ["All", "PowerSoft"])

    def test_receiver_email_field_is_mapped_exactly_from_report_api(self):
        record = {"receiver_email": "arif.bd08063ddd@gmail.com"}

        self.assertEqual(
            email_automation.report_record_value(record, "receiver_email", "receiver_mail", "recipient_mail", "recipient_email"),
            "arif.bd08063ddd@gmail.com",
        )

    def test_report_yes_no_never_displays_boolean_text(self):
        self.assertEqual(email_automation.report_yes_no(True), "Yes")
        self.assertEqual(email_automation.report_yes_no(False), "No")
        self.assertEqual(email_automation.report_yes_no("true"), "Yes")
        self.assertEqual(email_automation.report_yes_no("0"), "No")


if __name__ == "__main__":
    unittest.main()
