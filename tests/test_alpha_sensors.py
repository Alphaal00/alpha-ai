import unittest

import alpha_sensors


class SensorTests(unittest.TestCase):
    def test_user_input_is_bounded_and_tagged(self):
        reading = alpha_sensors.sense_user_input("  سلام  ")
        self.assertEqual(reading.content, "سلام")
        self.assertEqual(reading.trust, "user_supplied")
        self.assertTrue(reading.observed_at.endswith("+00:00"))

    def test_rejects_empty_user_input(self):
        with self.assertRaises(ValueError):
            alpha_sensors.sense_user_input(" ")

    def test_cloud_context_is_scoped_context_and_bounded(self):
        reading = alpha_sensors.sense_cloud_context(
            [{"role": "user", "content": "پرسش"}],
            [{"content": "ترجیح"}],
        )
        self.assertEqual(reading.sensor, "cloud_memory")
        self.assertIn("history[user]: پرسش", reading.content)
        self.assertIn("memory: ترجیح", reading.content)
        self.assertEqual(reading.trust, "user_scoped_untrusted_context")

    def test_runtime_sensor_does_not_expose_extra_fields(self):
        reading = alpha_sensors.sense_runtime_status(
            lambda: {
                "ready": True, "checkpoint": "/secret/path",
                "device": "cpu", "api_key": "must-not-leak",
            }
        )
        self.assertIn("model_ready=true", reading.content)
        self.assertIn("checkpoint_configured=true", reading.content)
        self.assertNotIn("/secret/path", reading.content)
        self.assertNotIn("must-not-leak", reading.content)

    def test_runtime_failure_is_nonfatal(self):
        reading = alpha_sensors.sense_runtime_status(
            lambda: (_ for _ in ()).throw(RuntimeError("failure"))
        )
        self.assertIn("unavailable", reading.content)

    def test_web_sensor_marks_external_data_untrusted(self):
        seen = []
        reading = alpha_sensors.sense_public_web(
            "  وضعیت   امروز ",
            lambda query: seen.append(query) or "نتایج وب",
        )
        self.assertEqual(seen, ["وضعیت امروز"])
        self.assertEqual(reading.trust, "untrusted_external")
        self.assertEqual(reading.content, "نتایج وب")

    def test_gps_requires_explicit_per_request_consent(self):
        with self.assertRaises(ValueError):
            alpha_sensors.sense_gps_location(
                {"latitude": 50.11, "longitude": 8.68}, consent=False
            )

    def test_gps_validates_ranges_and_returns_minimal_data(self):
        reading = alpha_sensors.sense_gps_location(
            {
                "latitude": 50.1109, "longitude": 8.6821,
                "accuracy_m": 12.5, "altitude": 1000,
                "device_id": "private-device",
            },
            consent=True,
        )
        self.assertEqual(reading.sensor, "gps_location")
        self.assertEqual(reading.trust, "user_consented_sensitive")
        self.assertIn("latitude=50.11090", reading.content)
        self.assertIn("accuracy_m=12.5", reading.content)
        self.assertNotIn("altitude", reading.content)
        self.assertNotIn("private-device", reading.content)

    def test_gps_rejects_invalid_coordinates(self):
        with self.assertRaises(ValueError):
            alpha_sensors.sense_gps_location(
                {"latitude": 95, "longitude": 0}, consent=True
            )

    def test_render_requires_sensor_readings(self):
        reading = alpha_sensors.sense_user_input("سلام")
        rendered = alpha_sensors.render_observations([reading])
        self.assertIn("SENSOR=user_input", rendered)
        self.assertIn("TRUST=user_supplied", rendered)
        with self.assertRaises(TypeError):
            alpha_sensors.render_observations([{"sensor": "fake"}])


if __name__ == "__main__":
    unittest.main()
