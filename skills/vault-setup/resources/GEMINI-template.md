# دستورالعمل {{VAULT_TITLE}} (`{{PROJECT_ID}}`)

<!-- DB-ISOLATION-RULE -->
## مرز پروژه و دسترسی دیتابیس (`{{PROJECT_ID}}`)
- **پروژه‌ی فعال:** {{VAULT_TITLE}} (`project_id = {{PROJECT_ID}}`)
- **قانون دسترسی:** دسترسی در این سشن محدود به همین پوشه (`{{WORKSPACE_ROOT}}`) و دیتابیس محلی همین پروژه است. ورود به فایل‌های پروژه‌های دیگر ممنوع است.
- **تنظیمات و راهنمای سبک:** قبل از نگارش یا ویرایش جزوه‌ها، فایل‌های `vault-config.json` و `vault-handoff.md` را بخوان.
- **جستجوی سریع در دیتابیس:**
  `{{PYTHON_CMD}} db.py query --project={{PROJECT_ID}} "<عبارت>"`
- **لیست یا همگام‌سازی فایل‌ها (پس از هر افزودن/ویرایش اجباری است):**
  `{{PYTHON_CMD}} db.py list --project={{PROJECT_ID}}` | `{{PYTHON_CMD}} db.py sync --project={{PROJECT_ID}}`
<!-- /DB-ISOLATION-RULE -->
