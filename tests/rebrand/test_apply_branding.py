import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from rebrand.config import BrandingConfig
from rebrand.apply_branding import apply_branding, main as apply_branding_main


def _create_fixture_repo(root: Path, include_license: bool = True, include_icon: bool = True) -> None:
    if include_license:
        (root / "LICENCE").write_text("AGPL-3.0\n", encoding="utf-8")

    (root / "Cargo.toml").write_text(
        '[package]\nname = "rustdesk"\nversion = "1.5.5"\n\n[lib]\nname = "librustdesk"\n',
        encoding="utf-8",
    )

    hbb = root / "libs" / "hbb_common" / "src"
    hbb.mkdir(parents=True)
    (hbb / "config.rs").write_text(
        '    pub static ref APP_NAME: RwLock<String> = RwLock::new("RustDesk".to_owned());\n'
        'pub const RENDEZVOUS_SERVERS: &[&str] = &["rs-ny.rustdesk.com"];\n'
        'pub const RS_PUB_KEY: &str = "OeVuKk5nlHiXp+APNn0Y3pC1Iwpwn44JGqrQCsWqmBw=";\n',
        encoding="utf-8",
    )

    win_res = root / "flutter" / "windows" / "runner" / "resources"
    win_res.mkdir(parents=True)
    (root / "flutter" / "windows" / "runner" / "Runner.rc").write_text(
        '            VALUE "CompanyName", "Purslane Tech Pte. Ltd." "\\0"\n'
        '            VALUE "FileDescription", "RustDesk Remote Desktop" "\\0"\n'
        '            VALUE "InternalName", "rustdesk" "\\0"\n'
        '            VALUE "LegalCopyright", "Copyright © 2026 Purslane Tech Pte. Ltd. All rights reserved." "\\0"\n'
        '            VALUE "OriginalFilename", "rustdesk.exe" "\\0"\n'
        '            VALUE "ProductName", "RustDesk" "\\0"\n',
        encoding="utf-8",
    )
    Image.new("RGBA", (32, 32), (0, 0, 0, 255)).save(win_res / "app_icon.ico")

    (root / "flutter" / "assets").mkdir(parents=True)

    and_app = root / "flutter" / "android" / "app"
    (and_app / "src" / "main" / "res" / "values").mkdir(parents=True)
    (and_app / "src" / "main" / "res" / "mipmap-hdpi").mkdir(parents=True)
    kotlin_dir = and_app / "src" / "main" / "kotlin" / "com" / "carriez" / "flutter_hbb"
    kotlin_dir.mkdir(parents=True)
    (and_app / "build.gradle").write_text(
        'android {\n    namespace "com.carriez.flutter_hbb"\n    defaultConfig {\n        applicationId "com.carriez.flutter_hbb"\n    }\n}\n',
        encoding="utf-8",
    )
    (and_app / "src" / "main" / "AndroidManifest.xml").write_text(
        '<manifest package="com.carriez.flutter_hbb">\n'
        '    <application android:label="RustDesk">\n'
        '        <intent-filter><data android:scheme="rustdesk" /></intent-filter>\n'
        '    </application>\n</manifest>\n',
        encoding="utf-8",
    )
    (and_app / "src" / "main" / "res" / "values" / "strings.xml").write_text(
        '<resources>\n    <string name="app_name">RustDesk</string>\n'
        '    <string name="accessibility_service_description">when RustDesk screen sharing</string>\n</resources>\n',
        encoding="utf-8",
    )
    (kotlin_dir / "MainService.kt").write_text(
        'const val DEFAULT_NOTIFY_TITLE = "RustDesk"\n'
        'val channelId = "RustDesk"\n'
        'val channelName = "RustDesk Service"\n'
        'description = "RustDesk Service Channel"\n',
        encoding="utf-8",
    )
    (kotlin_dir / "BootReceiver.kt").write_text(
        'Toast.makeText(context, "RustDesk is Open", Toast.LENGTH_LONG).show()\n',
        encoding="utf-8",
    )
    Image.new("RGBA", (72, 72), (0, 0, 0, 255)).save(
        and_app / "src" / "main" / "res" / "mipmap-hdpi" / "ic_launcher.png"
    )
    Image.new("RGBA", (162, 162), (0, 0, 0, 255)).save(
        and_app / "src" / "main" / "res" / "mipmap-hdpi" / "ic_launcher_foreground.png"
    )

    mac_cfg = root / "flutter" / "macos" / "Runner" / "Configs"
    mac_cfg.mkdir(parents=True)
    (mac_cfg / "AppInfo.xcconfig").write_text(
        "PRODUCT_NAME = RustDesk\n"
        "PRODUCT_BUNDLE_IDENTIFIER = com.carriez.flutterHbb\n"
        "PRODUCT_COPYRIGHT = Copyright © 2026 Purslane Tech Pte. Ltd. All rights reserved.\n",
        encoding="utf-8",
    )
    (root / "flutter" / "macos" / "Runner" / "Info.plist").write_text(
        "<plist><dict>\n"
        "\t<key>CFBundleURLName</key>\n\t<string>com.carriez.rustdesk</string>\n"
        "\t<key>CFBundleURLSchemes</key>\n\t<array>\n\t\t<string>rustdesk</string>\n\t</array>\n"
        "</dict></plist>\n",
        encoding="utf-8",
    )
    mac_proj = root / "flutter" / "macos" / "Runner.xcodeproj"
    mac_proj.mkdir(parents=True)
    (mac_proj / "project.pbxproj").write_text(
        "\t\t\t\tPRODUCT_BUNDLE_IDENTIFIER = com.carriez.rustdesk;\n"
        "\t\t\t\tPRODUCT_BUNDLE_IDENTIFIER = com.carriez.rustdesk;\n"
        "\t\t\t\tPRODUCT_BUNDLE_IDENTIFIER = com.carriez.rustdesk;\n",
        encoding="utf-8",
    )
    mac_xib = root / "flutter" / "macos" / "Runner" / "Base.lproj"
    mac_xib.mkdir(parents=True)
    (mac_xib / "MainMenu.xib").write_text(
        '<customObject customClass="AppDelegate" customModule="RustDesk" customModuleProvider="target">\n'
        '<menuItem title="APP_NAME" id="1">\n'
        '<menuItem title="About APP_NAME" id="2">\n'
        '<window title="APP_NAME" customClass="MainFlutterWindow" customModule="RustDesk" customModuleProvider="target">\n',
        encoding="utf-8",
    )
    (root / "flutter" / "macos" / "Runner" / "AppIcon.icns").write_bytes(b"ic00")

    if include_icon:
        assets = root / "rebrand" / "assets"
        assets.mkdir(parents=True)
        Image.new("RGBA", (1024, 1024), (20, 120, 220, 255)).save(assets / "icon.png")


class TestApplyBranding(unittest.TestCase):
    def test_apply_branding_updates_windows_android_macos_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_fixture_repo(root)
            cfg = BrandingConfig(
                app_name="SupportDesk",
                app_id="com.supportdesk.app",
                company_name="SupportDesk",
                icon_path="rebrand/assets/icon.png",
            )

            changed_first = apply_branding(root, cfg)
            self.assertGreater(len(changed_first), 0)

            rc = (root / "flutter/windows/runner/Runner.rc").read_text(encoding="utf-8")
            self.assertIn('VALUE "ProductName", "SupportDesk"', rc)
            self.assertIn('VALUE "FileDescription", "SupportDesk Remote Desktop"', rc)

            gradle = (root / "flutter/android/app/build.gradle").read_text(encoding="utf-8")
            self.assertIn('applicationId "com.supportdesk.app"', gradle)
            self.assertIn('namespace "com.carriez.flutter_hbb"', gradle)

            manifest = (root / "flutter/android/app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
            self.assertIn('android:label="SupportDesk"', manifest)
            self.assertIn('android:scheme="supportdesk"', manifest)

            strings_xml = (root / "flutter/android/app/src/main/res/values/strings.xml").read_text(encoding="utf-8")
            self.assertIn('<string name="app_name">SupportDesk</string>', strings_xml)
            self.assertIn("SupportDesk screen sharing", strings_xml)

            main_svc = (root / "flutter/android/app/src/main/kotlin/com/carriez/flutter_hbb/MainService.kt").read_text(encoding="utf-8")
            self.assertIn('DEFAULT_NOTIFY_TITLE = "SupportDesk"', main_svc)
            self.assertIn('channelName = "SupportDesk Service"', main_svc)
            boot_rx = (root / "flutter/android/app/src/main/kotlin/com/carriez/flutter_hbb/BootReceiver.kt").read_text(encoding="utf-8")
            self.assertIn('"SupportDesk is Open"', boot_rx)

            xcconfig = (root / "flutter/macos/Runner/Configs/AppInfo.xcconfig").read_text(encoding="utf-8")
            self.assertIn("PRODUCT_NAME = SupportDesk", xcconfig)
            self.assertIn("PRODUCT_BUNDLE_IDENTIFIER = com.supportdesk.app", xcconfig)

            pbxproj = (root / "flutter/macos/Runner.xcodeproj/project.pbxproj").read_text(encoding="utf-8")
            self.assertNotIn("com.carriez.rustdesk", pbxproj)
            self.assertEqual(pbxproj.count("PRODUCT_BUNDLE_IDENTIFIER = com.supportdesk.app;"), 3)

            xib = (root / "flutter/macos/Runner/Base.lproj/MainMenu.xib").read_text(encoding="utf-8")
            self.assertNotIn("APP_NAME", xib)
            self.assertNotIn('customModule="RustDesk"', xib)
            self.assertIn('title="About SupportDesk"', xib)
            self.assertIn('customModule="SupportDesk"', xib)

            plist = (root / "flutter/macos/Runner/Info.plist").read_text(encoding="utf-8")
            self.assertIn("<string>com.supportdesk.app</string>", plist)
            self.assertIn("<string>supportdesk</string>", plist)

            icns_bytes = (root / "flutter/macos/Runner/AppIcon.icns").read_bytes()
            self.assertTrue(icns_bytes.startswith(b"icns"))
            self.assertTrue((root / "flutter/assets/icon.png").is_file())

            snapshot = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            apply_branding(root, cfg)
            for p, data in snapshot.items():
                self.assertEqual(p.read_bytes(), data, f"File {p} changed on second run")

    def test_apply_branding_keeps_rust_ffi_crate_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_fixture_repo(root)
            cargo_before = (root / "Cargo.toml").read_text(encoding="utf-8")
            cfg = BrandingConfig(
                app_name="SupportDesk",
                app_id="com.supportdesk.app",
                company_name="SupportDesk",
                icon_path="rebrand/assets/icon.png",
            )
            apply_branding(root, cfg)
            self.assertEqual((root / "Cargo.toml").read_text(encoding="utf-8"), cargo_before)

    def test_apply_branding_handles_empty_server_placeholder_and_overrides_when_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_fixture_repo(root)
            cfg_empty = BrandingConfig(
                app_name="SupportDesk",
                app_id="com.supportdesk.app",
                company_name="SupportDesk",
                icon_path="rebrand/assets/icon.png",
            )
            apply_branding(root, cfg_empty)
            cfg_rs = (root / "libs/hbb_common/src/config.rs").read_text(encoding="utf-8")
            self.assertIn('APP_NAME: RwLock<String> = RwLock::new("SupportDesk".to_owned())', cfg_rs)
            self.assertIn("rs-ny.rustdesk.com", cfg_rs)

            cfg_set = BrandingConfig(
                app_name="SupportDesk",
                app_id="com.supportdesk.app",
                company_name="SupportDesk",
                icon_path="rebrand/assets/icon.png",
                rendezvous_server="remote.supportdesk.id",
                rs_pub_key="TestPubKey123==",
            )
            apply_branding(root, cfg_set)
            cfg_rs_after = (root / "libs/hbb_common/src/config.rs").read_text(encoding="utf-8")
            self.assertIn('RENDEZVOUS_SERVERS: &[&str] = &["remote.supportdesk.id"]', cfg_rs_after)
            self.assertIn('RS_PUB_KEY: &str = "TestPubKey123=="', cfg_rs_after)

    def test_apply_branding_requires_partial_server_pair_to_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_fixture_repo(root)
            cfg_partial = BrandingConfig(
                app_name="SupportDesk",
                app_id="com.supportdesk.app",
                company_name="SupportDesk",
                icon_path="rebrand/assets/icon.png",
                rendezvous_server="remote.supportdesk.id",
                rs_pub_key="",
            )
            with self.assertRaisesRegex(ValueError, "RS_PUB_KEY"):
                apply_branding(root, cfg_partial)

    def test_apply_branding_requires_agpl_license_and_icon_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_fixture_repo(root, include_license=False)
            cfg = BrandingConfig(
                app_name="SupportDesk",
                app_id="com.supportdesk.app",
                company_name="SupportDesk",
                icon_path="rebrand/assets/icon.png",
            )
            with self.assertRaises(FileNotFoundError):
                apply_branding(root, cfg)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_fixture_repo(root, include_icon=False)
            cfg = BrandingConfig(
                app_name="SupportDesk",
                app_id="com.supportdesk.app",
                company_name="SupportDesk",
                icon_path="rebrand/assets/icon.png",
            )
            with self.assertRaises(FileNotFoundError):
                apply_branding(root, cfg)

    def test_apply_branding_cli_main_runs_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_fixture_repo(root)
            cfg_path = root / "rebrand" / "branding.json"
            cfg_path.write_text(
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
            rc = apply_branding_main(["--repo-root", str(root), "--config", "rebrand/branding.json"])
            self.assertEqual(rc, 0)
            self.assertIn("SupportDesk", (root / "flutter/macos/Runner/Base.lproj/MainMenu.xib").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
