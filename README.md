# Knowledge Vault — Antigravity Plugin

پلاگین **Workspace-level** برای **Google Antigravity** جهت ساخت و مدیریت یک «بانک دانش و جزوه» کاملاً ایزوله، قابل جست‌وجو و چندسکویی (Windows / macOS / Linux):

- ویزارد راه‌اندازی تعاملی (`vault-setup`)
- موتور جست‌وجوی سریع تمام‌متن **SQLite FTS5** با نرمال‌سازی فارسی/عربی/انگلیسی، ارقام و نیم‌فاصله — بدون نیاز به `pip install`
- استخراج موازی متن صوت و ویدیو با **`ffmpeg` + زیرعامل‌های سریع `Flash`** (`media-ingest`)
- بررسی دقیق اسلایدهای PDF و فایل‌های صفحه‌گسترده
- تبدیل یادداشت‌های خام به جزوه‌های ساختاریافته و همگام‌سازی خودکار با دیتابیس (`vault-curate`)

---

## پیش‌نیازهای سیستم

1. **Python 3.8 یا بالاتر** (دارای `sqlite3` داخلی — بدون وابستگی خارجی):
   - **Windows (PowerShell):**
     ```powershell
     winget install Python.Python.3.12
     ```
     *(مطمئن شوید `python --version` یا `py -3 --version` نسخه واقعی برمی‌گرداند و فقط شورتکات Microsoft Store نیست.)*
   - **macOS:**
     ```bash
     brew install python
     ```
   - **Linux (Ubuntu / Debian):**
     ```bash
     sudo apt update && sudo apt install -y python3
     ```

2. **`ffmpeg` و `ffprobe`** *(فقط برای پردازش فایل‌های صوتی و ویدیویی)*:
   - **Windows (PowerShell):**
     ```powershell
     winget install Gyan.FFmpeg
     ```
   - **macOS:**
     ```bash
     brew install ffmpeg
     ```
   - **Linux (Ubuntu / Debian):**
     ```bash
     sudo apt update && sudo apt install -y ffmpeg
     ```

---

## روش نصب (Workspace-level)

### روش ۱: نصب با `git clone`
داخل پوشه‌ی مخزن یادگیری خودتان (مثلاً `My-Learning-Vault`):

```bash
git clone https://github.com/amirrzabaradaran-bit/knowledge-vault.git .agents/plugins/knowledge-vault
```

### روش ۲: کپی دستی
پوشه‌ی `knowledge-vault` را در این مسیر قرار دهید:

```text
My-Learning-Vault/
└── .agents/
    └── plugins/
        └── knowledge-vault/
            ├── plugin.json
            ├── README.md
            ├── assets/
            │   └── logo.svg
            └── skills/
                ├── vault-setup/
                ├── media-ingest/
                └── vault-curate/
```

---

## شروع سریع با ویزارد `vault-setup`

1. پوشه‌ی `My-Learning-Vault` را در **Antigravity** باز کنید.
   *(اگر صفحه‌ی پلاگین‌ها کش قبلی را نشان داد، یک‌بار UI را رفرش یا برنامه را ری‌استارت کنید.)*
2. یکی از پرامپت‌های پیشنهادی را بزنید یا بنویسید:
   > «بانک دیتای یادگیری من رو راه‌اندازی کن»
3. ویزارد **`vault-setup`** به‌صورت تعاملی:
   - نصب بودن `Python 3.8+` و `ffmpeg` / `ffprobe` را روی سیستم چک می‌کند.
   - ۴–۵ سؤال کوتاه می‌پرسد (نام و شناسه‌ی مخزن، زیرپوشه‌ها، سبک سخت‌گیری جزوه‌ها، زبان خروجی و سیاست فایل‌های `inbox/`).
   - پوشه‌ها، `db.py` شخصی‌سازی‌شده، `vault-config.json`، `vault-handoff.md`، `GEMINI.md` و `AGENTS.md` را می‌سازد و اولین `sync` را اجرا می‌کند.
4. از این به بعد هر فایل `.mp4`, `.mkv`, `.m4a`, `.mp3`, `.wav`, `.pdf` یا `.xlsx` را در `inbox/` بگذارید و از ایجنت بخواهید آن را پیاده‌سازی و جزوه‌سازی کند.

---

## اجرای تست‌های خودکار دیتابیس

برای تست دستورهای `sync`، `query` (فارسی/عربی/انگلیسی/ارقام/نیم‌فاصله)، `list` و `stats` روی یک پوشه‌ی موقت:

```bash
python -m unittest discover -s tests -v
```
*(روی macOS/Linux از `python3` استفاده کنید.)*

---

## مجوز (License)

این پروژه تحت مجوز [MIT](./LICENSE) منتشر شده است.
