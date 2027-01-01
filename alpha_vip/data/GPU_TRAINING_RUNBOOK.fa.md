# اجرای آموزش ابری — ALPHA AI 7.1 VIP

این راهنما برای اجرای واقعی روی میزبان GPU ابری است. GitHub-hosted runner این مخزن فقط آزمون CPU را اجرا می‌کند و GPU آموزش فراهم نمی‌کند.

## وضعیت مجاز فعلی

تا زمانی که `alpha_vip/data/manifest.json` دارای حداقل یک رکورد مستند با `approval_status: approved` نباشد، آماده‌سازی corpus و آموزش باید متوقف بماند. فهرست فعلی خالی است؛ بنابراین این دستورات فعلاً فقط دستورالعمل آینده‌اند، نه گزارش اجرای انجام‌شده.

## ۱. آماده‌سازی محیط روی میزبان GPU

از محیط Linux با NVIDIA GPU، درایور سازگار و Python 3.11 استفاده شود. دادهٔ خام را فقط در فضای خصوصی و مطابق مجوز منبع نگه دارید؛ آن را به GitHub عمومی commit نکنید.

```bash
git clone --branch alpha-7.1-vip https://github.com/Alphaal00/alpha-ai.git
cd alpha-ai
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r alpha_vip/requirements.txt
```

نصب PyTorch باید با نسخهٔ CUDA سازگار با درایور میزبان انجام شود. اگر wheel نصب‌شده CUDA را پشتیبانی نکند، preflight عمداً رد می‌شود.

## ۲. بررسی GPU قبل از هر آموزش

```bash
python -m alpha_vip.gpu_preflight --min-free-gib 8
```

خروجی موفق فقط به معنی شناسایی GPU و ساخت آزمایشی مدل با وزن تصادفی است؛ به معنی شروع آموزش نیست. مقدار ۸ GiB یک حداقل عملیاتی قابل تنظیم برای این بررسی است، نه تضمین کافی بودن GPU برای هر اندازهٔ مدل یا batch.

## ۳. آماده‌سازی corpus ممیزی‌شده

پس از تأیید حقوقی و ثبت منبع در manifest، فایل ورودی JSONL باید هر رکورد را با `source_id`، `document_id` و `text` ارائه کند. برای منابع نیازمند انتساب، شناسه رکورد، نویسنده، URL و مجوز همان رکورد نیز الزامی است.

```bash
python -m alpha_vip.prepare_corpus \
  --input /secure-data/approved-raw.jsonl \
  --manifest alpha_vip/data/manifest.json \
  --output /secure-data/alpha-prepared.jsonl
```

این مرحله متن را نرمال می‌کند، رکوردهای دارای الگوهای ایمیل/URL/شماره را کنار می‌گذارد، تکراری دقیق را حذف می‌کند، split سندمحور می‌سازد و گزارش hash تولید می‌کند. فیلترهای الگو‌محور تضمین حذف همهٔ داده‌های شخصی نیستند؛ بازبینی انسانی همچنان لازم است.

## ۴. اجرای آموزش از وزن‌های تصادفی

فقط پس از تأیید گزارش آماده‌سازی و بازبینی نمونه‌ها:

```bash
python -m alpha_vip.train \
  --data /secure-data/alpha-prepared.jsonl \
  --manifest alpha_vip/data/manifest.json \
  --output /secure-checkpoints/alpha-7.1-vip.pt \
  --max-steps 1000 \
  --save-every 100
```

برای ادامهٔ یک اجرای قطع‌شده، از همان corpus، گزارش ممیزی، tokenizer و manifest استفاده کنید و checkpoint را با `--resume` بدهید. تغییر hash داده یا گزارش ممیزی باید resume را متوقف کند.

## ۵. نگهداری و انتشار

- فایل خام و corpus آماده‌شده فقط در فضای ابری خصوصی و مجاز نگهداری شود.
- checkpointها و tokenizer باید نسخه‌دار و دارای SHA-256 باشند.
- فایل‌های بزرگ را به‌صورت خودکار به Git commit نکنید؛ از مخزن artifact خصوصی با کنترل دسترسی و سیاست retention استفاده کنید.
- انتشار وزن‌ها تنها پس از بازبینی تعهدات مجوزی تمام منابع و ارزیابی مستقل مجاز است.
- نتیجهٔ آموزش باید شامل commit سورس، شناسهٔ اجرا، GPU، تنظیمات، hash داده، hash tokenizer، loss اعتبارسنجی/آزمون و گزارش ارزیابی باشد.

## معیار توقف

هر خطای مجوز، منشأ نامعلوم، دادهٔ شخصیِ حل‌نشده، نبود GPU CUDA، کمبود حافظه، عدم تطبیق hash یا split ناقص باید اجرای آموزش را متوقف کند. تست‌های synthetic فقط سلامت نرم‌افزار را می‌سنجند و هرگز به‌عنوان داده یا پیشرفت مدل محصول گزارش نمی‌شوند.
