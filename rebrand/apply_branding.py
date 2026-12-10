from __future__ import annotations

import argparse
import io
from pathlib import Path
import re
from typing import Callable

from PIL import Image

from rebrand.config import BrandingConfig, load_branding_config

_ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
_ANDROID_MIPMAP_DENSITIES = ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi")


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "", name.lower())
    if not slug:
        raise ValueError("app_name must contain at least one alphanumeric character")
    return slug


def _patch_text_file(
    path: Path, transforms: list[Callable[[str], str]], changed: list[Path]
) -> None:
    if not path.is_file():
        return
    original = path.read_text(encoding="utf-8")
    updated = original
    for fn in transforms:
        updated = fn(updated)
    if updated != original:
        path.write_text(updated, encoding="utf-8")
        changed.append(path)


def _replace_regex(
    pattern: str, replacement: str | Callable[[re.Match[str]], str]
) -> Callable[[str], str]:
    compiled = re.compile(pattern, re.MULTILINE)
    return lambda text: compiled.sub(replacement, text)


def _save_if_changed(path: Path, data: bytes, changed: list[Path]) -> None:
    if path.is_file() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    changed.append(path)


def _render_icon_bytes(
    img: Image.Image, size: tuple[int, int], fmt: str, **kwargs: object
) -> bytes:
    buf = io.BytesIO()
    if fmt == "ICO":
        img.save(buf, format="ICO", sizes=kwargs.get("sizes", _ICO_SIZES))
    elif fmt == "ICNS":
        img.resize(size, Image.Resampling.LANCZOS).save(buf, format="ICNS")
    else:
        img.resize(size, Image.Resampling.LANCZOS).save(buf, format="PNG")
    return buf.getvalue()


def _render_adaptive_foreground(img: Image.Image, size: tuple[int, int]) -> bytes:
    """Place the logo inside the 66% Android adaptive-icon safe zone on a transparent canvas."""
    w, h = size
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    inner = (max(1, int(w * 0.66)), max(1, int(h * 0.66)))
    resized = img.resize(inner, Image.Resampling.LANCZOS)
    canvas.paste(resized, ((w - inner[0]) // 2, (h - inner[1]) // 2), resized)
    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def _apply_icons(repo_root: Path, icon_path: Path, changed: list[Path]) -> None:
    if not icon_path.is_file():
        raise FileNotFoundError(f"Branding icon file not found: {icon_path}")

    with Image.open(icon_path) as src:
        rgba = src.convert("RGBA")

        flutter_assets = repo_root / "flutter" / "assets"
        if flutter_assets.is_dir():
            _save_if_changed(
                flutter_assets / "icon.png",
                _render_icon_bytes(rgba, (256, 256), "PNG"),
                changed,
            )

        win_ico = repo_root / "flutter" / "windows" / "runner" / "resources" / "app_icon.ico"
        if win_ico.parent.is_dir():
            _save_if_changed(win_ico, _render_icon_bytes(rgba, (256, 256), "ICO"), changed)

        mac_icns = repo_root / "flutter" / "macos" / "Runner" / "AppIcon.icns"
        if mac_icns.parent.is_dir():
            _save_if_changed(mac_icns, _render_icon_bytes(rgba, (1024, 1024), "ICNS"), changed)

        res_dir = repo_root / "flutter" / "android" / "app" / "src" / "main" / "res"
        for density in _ANDROID_MIPMAP_DENSITIES:
            mip_dir = res_dir / f"mipmap-{density}"
            if not mip_dir.is_dir():
                continue
            for filename in ("ic_launcher.png", "ic_launcher_round.png", "ic_launcher_foreground.png"):
                target = mip_dir / filename
                if not target.is_file():
                    continue
                with Image.open(target) as existing:
                    target_size = existing.size
                data = (
                    _render_adaptive_foreground(rgba, target_size)
                    if filename == "ic_launcher_foreground.png"
                    else _render_icon_bytes(rgba, target_size, "PNG")
                )
                _save_if_changed(target, data, changed)


def apply_branding(repo_root: Path, config: BrandingConfig) -> list[Path]:
    """Idempotently apply white-label branding and optional server config to repo_root."""
    repo_root = Path(repo_root)
    if not (repo_root / "LICENCE").is_file() and not (repo_root / "LICENSE").is_file():
        raise FileNotFoundError("AGPL-3.0 LICENCE/LICENSE file is required in repository root")

    if bool(config.rendezvous_server) != bool(config.rs_pub_key):
        raise ValueError(
            "Both RENDEZVOUS_SERVER and RS_PUB_KEY must be provided together (or both left empty)"
        )

    changed: list[Path] = []
    scheme = _slugify(config.app_name)
    copyright_line = f"Copyright © 2026 {config.company_name}. All rights reserved."

    # 1. Core Rust config (keep Cargo.toml / FFI crate names untouched)
    hbb_transforms = [
        _replace_regex(
            r'(pub static ref APP_NAME:\s*RwLock<String>\s*=\s*RwLock::new\(")[^"]*("\.to_owned\(\)\);)',
            lambda m: f"{m.group(1)}{config.app_name}{m.group(2)}",
        ),
    ]
    if config.rendezvous_server and config.rs_pub_key:
        hbb_transforms.extend(
            [
                _replace_regex(
                    r'(pub const RENDEZVOUS_SERVERS:\s*&\[&str\]\s*=\s*&\[")[^"]*("\];)',
                    lambda m: f"{m.group(1)}{config.rendezvous_server}{m.group(2)}",
                ),
                _replace_regex(
                    r'(pub const RS_PUB_KEY:\s*&str\s*=\s*")[^"]*(";)',
                    lambda m: f"{m.group(1)}{config.rs_pub_key}{m.group(2)}",
                ),
            ]
        )
    _patch_text_file(repo_root / "libs" / "hbb_common" / "src" / "config.rs", hbb_transforms, changed)

    # 2. Windows runner resource metadata
    _patch_text_file(
        repo_root / "flutter" / "windows" / "runner" / "Runner.rc",
        [
            _replace_regex(
                r'(VALUE\s+"CompanyName",\s*")[^"]*(")',
                lambda m: f"{m.group(1)}{config.company_name}{m.group(2)}",
            ),
            _replace_regex(
                r'(VALUE\s+"FileDescription",\s*")[^"]*(")',
                lambda m: f"{m.group(1)}{config.app_name} Remote Desktop{m.group(2)}",
            ),
            _replace_regex(
                r'(VALUE\s+"LegalCopyright",\s*")[^"]*(")',
                lambda m: f"{m.group(1)}{copyright_line}{m.group(2)}",
            ),
            _replace_regex(
                r'(VALUE\s+"ProductName",\s*")[^"]*(")',
                lambda m: f"{m.group(1)}{config.app_name}{m.group(2)}",
            ),
        ],
        changed,
    )

    # 3. Android Gradle, Manifest, strings.xml, and Kotlin service/receiver strings
    _patch_text_file(
        repo_root / "flutter" / "android" / "app" / "build.gradle",
        [
            _replace_regex(
                r'(applicationId\s+")[^"]*(")',
                lambda m: f"{m.group(1)}{config.app_id}{m.group(2)}",
            ),
        ],
        changed,
    )
    _patch_text_file(
        repo_root / "flutter" / "android" / "app" / "src" / "main" / "AndroidManifest.xml",
        [
            _replace_regex(
                r'(android:label=")[^"]*(")',
                lambda m: f"{m.group(1)}{config.app_name}{m.group(2)}",
            ),
            _replace_regex(
                r'(<data\s+android:scheme=")[^"]*(")',
                lambda m: f"{m.group(1)}{scheme}{m.group(2)}",
            ),
        ],
        changed,
    )
    _patch_text_file(
        repo_root / "flutter" / "android" / "app" / "src" / "main" / "res" / "values" / "strings.xml",
        [
            _replace_regex(
                r'(<string name="app_name">)[^<]*(</string>)',
                lambda m: f"{m.group(1)}{config.app_name}{m.group(2)}",
            ),
            _replace_regex(
                r"(when\s+)[A-Za-z0-9_-]+(\s+screen sharing)",
                lambda m: f"{m.group(1)}{config.app_name}{m.group(2)}",
            ),
            _replace_regex(
                r"(Keeps the\s+)[A-Za-z0-9_-]+(\s+remote desktop host)",
                lambda m: f"{m.group(1)}{config.app_name}{m.group(2)}",
            ),
        ],
        changed,
    )
    kotlin_dir = (
        repo_root / "flutter" / "android" / "app" / "src" / "main" / "kotlin" / "com" / "carriez" / "flutter_hbb"
    )
    _patch_text_file(
        kotlin_dir / "MainService.kt",
        [
            _replace_regex(
                r'(DEFAULT_NOTIFY_TITLE\s*=\s*")[^"]*(")',
                lambda m: f"{m.group(1)}{config.app_name}{m.group(2)}",
            ),
            _replace_regex(
                r'(val channelId\s*=\s*")[^"]*(")',
                lambda m: f"{m.group(1)}{config.app_name}{m.group(2)}",
            ),
            _replace_regex(
                r'(val channelName\s*=\s*")[^"]*(")',
                lambda m: f"{m.group(1)}{config.app_name} Service{m.group(2)}",
            ),
            _replace_regex(
                r'(description\s*=\s*")[^"]*(")',
                lambda m: f"{m.group(1)}{config.app_name} Service Channel{m.group(2)}",
            ),
        ],
        changed,
    )
    _patch_text_file(
        kotlin_dir / "BootReceiver.kt",
        [
            _replace_regex(
                r'(")[A-Za-z0-9_-]+( is Open")',
                lambda m: f"{m.group(1)}{config.app_name}{m.group(2)}",
            ),
        ],
        changed,
    )

    # 4. macOS AppInfo.xcconfig, project.pbxproj, Info.plist, and MainMenu.xib
    _patch_text_file(
        repo_root / "flutter" / "macos" / "Runner" / "Configs" / "AppInfo.xcconfig",
        [
            _replace_regex(r"^(PRODUCT_NAME\s*=\s*).*$", lambda m: f"{m.group(1)}{config.app_name}"),
            _replace_regex(
                r"^(PRODUCT_BUNDLE_IDENTIFIER\s*=\s*).*$",
                lambda m: f"{m.group(1)}{config.app_id}",
            ),
            _replace_regex(
                r"^(PRODUCT_COPYRIGHT\s*=\s*).*$",
                lambda m: f"{m.group(1)}{copyright_line}",
            ),
        ],
        changed,
    )
    _patch_text_file(
        repo_root / "flutter" / "macos" / "Runner.xcodeproj" / "project.pbxproj",
        [
            _replace_regex(
                r"(PRODUCT_BUNDLE_IDENTIFIER\s*=\s*)[^;]+(;)",
                lambda m: f"{m.group(1)}{config.app_id}{m.group(2)}",
            ),
        ],
        changed,
    )
    _patch_text_file(
        repo_root / "flutter" / "macos" / "Runner" / "Info.plist",
        [
            _replace_regex(
                r"(<key>CFBundleURLName</key>\s*<string>)[^<]*(</string>)",
                lambda m: f"{m.group(1)}{config.app_id}{m.group(2)}",
            ),
            _replace_regex(
                r"(<key>CFBundleURLSchemes</key>\s*<array>\s*<string>)[^<]*(</string>)",
                lambda m: f"{m.group(1)}{scheme}{m.group(2)}",
            ),
        ],
        changed,
    )
    _patch_text_file(
        repo_root / "flutter" / "macos" / "Runner" / "Base.lproj" / "MainMenu.xib",
        [
            _replace_regex(r"\bAPP_NAME\b", lambda _: config.app_name),
            _replace_regex(
                r'(customModule=")[^"]*(")',
                lambda m: f"{m.group(1)}{config.app_name}{m.group(2)}",
            ),
        ],
        changed,
    )

    # 5. Platform icons (required)
    icon_file = Path(config.icon_path)
    if not icon_file.is_absolute():
        icon_file = repo_root / icon_file
    _apply_icons(repo_root, icon_file, changed)

    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply white-label branding to SupportDesk")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--config", type=Path, default=Path("rebrand/branding.json"))
    args = parser.parse_args(argv)

    cfg_path = args.config if args.config.is_absolute() else args.repo_root / args.config
    config = load_branding_config(cfg_path)
    changed = apply_branding(args.repo_root, config)
    print(f"Applied branding '{config.app_name}' ({config.app_id}); updated {len(changed)} file(s).")
    for path in changed:
        print(f" - {path.relative_to(args.repo_root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
