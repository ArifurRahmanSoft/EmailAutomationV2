import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import email_automation


class SynchronizationWorkflowTests(unittest.TestCase):
    def test_synchronization_order_is_reply_bounce_then_tracking_sync(self):
        calls = []
        original_reply = email_automation.run_reply_tracking
        original_bounce = email_automation.run_bounce_detection
        original_tracking = email_automation.tracking_sync_service
        original_log = email_automation.synchronization_flow_log

        class FakeTrackingSync:
            def sync(self, last_sync_time, full_synchronization_debug=False):
                calls.append("tracking-sync")
                return {
                    "records_downloaded": 1,
                    "rows_updated": 1,
                    "download_records_received": 0,
                    "download_rows_updated": 0,
                    "bounce_records_received": 0,
                    "bounce_rows_updated": 0,
                    "execution_time": 0.01,
                    "last_sync_time": "server-cursor",
                }

        try:
            email_automation.synchronization_flow_log = lambda event, **values: calls.append(f"log:{event}")
            email_automation.run_reply_tracking = lambda: calls.append("reply") or {"detected": 1, "registered": 1, "skipped": 0, "errors": 0}
            email_automation.run_bounce_detection = lambda: calls.append("bounce") or {"detected": 1, "registered": 1, "duplicates": 0, "skipped": 0, "errors": 0}
            email_automation.tracking_sync_service = lambda: FakeTrackingSync()

            result = email_automation.synchronize_with_bounce("previous-cursor", False)

            self.assertEqual([item for item in calls if item in ("reply", "bounce", "tracking-sync")], ["reply", "bounce", "tracking-sync"])
            self.assertLess(calls.index("log:Reply Tracking Started") if "log:Reply Tracking Started" in calls else calls.index("reply"), calls.index("bounce"))
            self.assertLess(calls.index("bounce"), calls.index("tracking-sync"))
            self.assertEqual(result["reply_registered"], 1)
            self.assertEqual(result["bounce_registered"], 1)
            self.assertEqual(result["last_sync_time"], "server-cursor")
        finally:
            email_automation.run_reply_tracking = original_reply
            email_automation.run_bounce_detection = original_bounce
            email_automation.tracking_sync_service = original_tracking
            email_automation.synchronization_flow_log = original_log


if __name__ == "__main__":
    unittest.main()
