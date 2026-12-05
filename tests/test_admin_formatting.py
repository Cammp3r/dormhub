import unittest
from datetime import datetime, timezone

from ui.admin import _format_timestamp


class TimestampFormattingTests(unittest.TestCase):
    def test_formats_api_iso_timestamp(self):
        self.assertEqual(
            _format_timestamp("2026-12-05T13:15:00+00:00"),
            "05.12.2026 13:15",
        )

    def test_formats_datetime_value(self):
        value = datetime(2026, 12, 5, 13, 15, tzinfo=timezone.utc)
        self.assertEqual(_format_timestamp(value), "05.12.2026 13:15")


if __name__ == "__main__":
    unittest.main()
