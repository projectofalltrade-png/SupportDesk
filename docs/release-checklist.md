# SupportDesk Release & Activation Checklist

Checklist ini digunakan saat Anda sudah siap mengaktifkan server pribadi (`hbbs`/`hbbr`), sertifikat signing produksi, dan mempublikasikan rilis komersial **SupportDesk** untuk **Windows**, **Android**, dan **macOS**.

---

## 1. Persiapan Merek & Push ke GitHub (Sekarang)

1. Periksa nilai di `rebrand/branding.json` (`app_name`, `app_id`, `company_name`). Saat ini terisi default `SupportDesk` / `com.supportdesk.app`.
2. Ganti `rebrand/assets/icon.png` dengan logo master **1024×1024 PNG** milik Anda (saat ini berisi salinan placeholder dari ikon upstream).
3. Jalankan ulang verifikasi lokal:
   - `python -m unittest discover -v`
   - `python -m rebrand.apply_branding --config rebrand/branding.json`
4. Inisialisasi Git & push folder `C:\SupportDesk` ke repositori GitHub Anda, lalu uji workflow **SupportDesk Rebrand Release** (`.github/workflows/rebrand-release.yml`) via menu **Actions → Run workflow** untuk mendapatkan artefak uji coba Windows, Android, dan macOS.

---

## 2. Aktivasi Server ID & Relay (`hbbs` / `hbbr`) — Menyusul

1. Siapkan VPS Linux dengan IP publik statis dan arahkan domain/subdomain (misalnya `remote.domainanda.com`).
2. Buka port firewall untuk `hbbs`/`hbbr` (umumnya TCP `21115–21119` dan UDP `21116`) dan jalankan `rustdesk-server` OSS (`hbbs` + `hbbr`).
3. Salin isi file kunci publik `id_ed25519.pub` yang dibuat oleh `hbbs`.
4. Uji koneksi manual dari klien ke alamat server dan public key tersebut sebelum memasukkannya ke build otomatis.

---

## 3. Aktivasi Code Signing & GitHub Secrets — Menyusul

Tambahkan GitHub Repository Secrets berikut di **Settings → Secrets and variables → Actions** pada repo GitHub Anda:

- **Server Default Tertanam (Opsional sebelum VPS siap, wajib diisi bersama):**
  - `RENDEZVOUS_SERVER` — host/domain VPS Anda (tanpa port, mis. `remote.domainanda.com`)
  - `RS_PUB_KEY` — isi `id_ed25519.pub` dari `hbbs`
- **Windows Code Signing (Agar lolos Microsoft SmartScreen):**
  - `WINDOWS_CERT_PFX_BASE64` — file `.pfx` sertifikat Authenticode dalam format Base64
  - `WINDOWS_CERT_PASSWORD` — password `.pfx`
- **Android Release Signing (Wajib untuk Play Store / update konsisten):**
  - `ANDROID_SIGNING_KEY` — file keystore `.jks` dalam format Base64
  - `ANDROID_ALIAS`, `ANDROID_KEY_STORE_PASSWORD`, `ANDROID_KEY_PASSWORD`
- **macOS Developer ID Signing & Notarization (Agar lolos Gatekeeper):**
  - `MACOS_P12_BASE64` — sertifikat Developer ID Application `.p12` dalam format Base64
  - `MACOS_P12_PASSWORD`
  - `MACOS_CODESIGN_IDENTITY` — string identitas sertifikat, mis. `"Developer ID Application: Nama Perusahaan (TEAMID)"`
  - `MACOS_NOTARIZE_JSON` — file JSON kredensial App Store Connect API key untuk `rcodesign notary-submit` dalam format Base64 (opsional untuk notarization otomatis)

---

## 4. Kepatuhan Lisensi AGPL-3.0

- Pertahankan file `LICENCE` dan pemberitahuan hak cipta asli RustDesk di repositori.
- Cantumkan tautan ke repositori kode sumber **SupportDesk** (berisi modifikasi klien di bawah AGPL-3.0) pada halaman unduhan/dokumentasi untuk pelanggan.

---

## 5. Matriks Verifikasi Akhir (Sebelum Rilis ke Pelanggan)

- [ ] **Windows:** Instal/jalankan hasil `SupportDesk-windows-x86_64`, pastikan ikon, judul jendela, dan metadata properti EXE menampilkan `SupportDesk` serta tidak diblokir SmartScreen setelah ditandatangani.
- [ ] **Android:** Instal `SupportDesk-1.5.5-aarch64.apk` di perangkat uji, pastikan `applicationId` unik (`com.supportdesk.app`), dapat terinstal berdampingan dengan RustDesk resmi, serta izin `AccessibilityService` dan `MediaProjection` berjalan normal.
- [ ] **macOS:** Instal `SupportDesk-1.5.5-aarch64.dmg` / `x86_64.dmg`, pastikan lolos Gatekeeper setelah signed+notarized serta izin *Screen Recording* dan *Accessibility* berjalan normal.
- [ ] **Sesi Lintas Platform:** Verifikasi koneksi remote dua arah via server `hbbs`/`hbbr` Anda:
  - [ ] Windows ↔ Android
  - [ ] Windows ↔ macOS
  - [ ] Android ↔ macOS
