import json
import tempfile
import unittest
from pathlib import Path

from rebrand.config import BrandingConfig, load_branding_config


class TestBrandingConfig(unittest.TestCase):
    def test_load_branding_config_valid_and_env_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_file = Path(tmp) / "branding.json"
            cfg_file.write_text(
                json.dumps(
                    {
                        "app_name": "SupportDesk",
                        "app_id": "com.supportdesk.app",
                        "company_name": "SupportDesk",
                        "icon_path": "rebrand/assets/icon.png",
                        "rendezvous_server": "",
                        "rs_pub_key": "",
                    }
                ),
                encoding="utf-8",
            )
            cfg = load_branding_config(
                cfg_file,
                env={"RENDEZVOUS_SERVER": "rs.supportdesk.id", "RS_PUB_KEY": "abc123=="},
            )
            self.assertIsInstance(cfg, BrandingConfig)
            self.assertEqual(cfg.app_name, "SupportDesk")
            self.assertEqual(cfg.app_id, "com.supportdesk.app")
            self.assertEqual(cfg.company_name, "SupportDesk")
            self.assertEqual(cfg.rendezvous_server, "rs.supportdesk.id")
            self.assertEqual(cfg.rs_pub_key, "abc123==")

    def test_load_branding_config_allows_empty_server_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_file = Path(tmp) / "branding.json"
            cfg_file.write_text(
                json.dumps(
                    {
                        "app_name": "SupportDesk",
                        "app_id": "com.supportdesk.app",
                        "company_name": "SupportDesk",
                        "icon_path": "rebrand/assets/icon.png",
                    }
                ),
                encoding="utf-8",
            )
            cfg = load_branding_config(cfg_file, env={"RENDEZVOUS_SERVER": "  ", "RS_PUB_KEY": ""})
            self.assertEqual(cfg.rendezvous_server, "")
            self.assertEqual(cfg.rs_pub_key, "")

    def test_load_branding_config_rejects_invalid_app_id(self):
        for bad_id in ("Com.SupportDesk.App", "com.supportdesk", "com.support desk.app", "123.app.id"):
            with self.subTest(bad_id=bad_id), tempfile.TemporaryDirectory() as tmp:
                cfg_file = Path(tmp) / "branding.json"
                cfg_file.write_text(
                    json.dumps(
                        {
                            "app_name": "SupportDesk",
                            "app_id": bad_id,
                            "company_name": "SupportDesk",
                            "icon_path": "rebrand/assets/icon.png",
                        }
                    ),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ValueError, "app_id"):
                    load_branding_config(cfg_file, env={})

    def test_load_branding_config_rejects_non_string_and_unsafe_names(self):
        invalid_cases = [
            ({"app_name": None}, "app_name"),
            ({"app_name": "Support Desk"}, "app_name"),
            ({"app_name": "-SupportDesk"}, "app_name"),
            ({"app_name": 'Support"Desk'}, "app_name"),
            ({"company_name": None}, "company_name"),
            ({"company_name": 'Support<Corp>'}, "company_name"),
        ]
        for override, expected_key in invalid_cases:
            with self.subTest(override=override), tempfile.TemporaryDirectory() as tmp:
                payload = {
                    "app_name": "SupportDesk",
                    "app_id": "com.supportdesk.app",
                    "company_name": "SupportDesk",
                    "icon_path": "rebrand/assets/icon.png",
                }
                payload.update(override)
                cfg_file = Path(tmp) / "branding.json"
                cfg_file.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, expected_key):
                    load_branding_config(cfg_file, env={})


if __name__ == "__main__":
    unittest.main()
