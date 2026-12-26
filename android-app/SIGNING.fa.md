# ساخت کلید امضا و AAB برای Google Play

این راهنما برای امضای امن نسخه با GitHub Actions و حفظ کلید ثابت مالک است.
کلید را روی رایانهٔ مورداعتماد خودتان **یک‌بار** بسازید و تا تمام نسخه‌های
بعدی همان فایل، رمزها و alias را نگه دارید. فایل keystore و رمزها را در مخزن
Git، پیام‌رسان، issue یا چت ارسال نکنید. برای اپ جدید، در Play Console از
**Google Play App Signing** استفاده کنید؛ کلید این راهنما upload key است و
کلید app-signing را Google مدیریت می‌کند.

## ۱. ساخت upload keystore

با JDK 17، در ترمینال این دستور را اجرا کنید. `keytool` برای رمز و اطلاعات
گواهی سؤال می‌کند؛ رمز قوی انتخاب کنید و آن را در جای امن نگه دارید.

```sh
keytool -genkeypair -v \
  -keystore "$HOME/alpha-ai-upload.jks" \
  -storetype JKS \
  -keyalg RSA -keysize 2048 -validity 10000 \
  -alias alpha-ai-upload
```

از keystore و رمزهای آن نسخهٔ پشتیبان امن تهیه کنید. اگر کلید upload گم شود،
بازیابی آن مستلزم طی‌کردن فرایند Google Play است.

## ۲. افزودن Secrets به GitHub

فایل را در رایانهٔ خودتان base64 کنید؛ خروجی این فرمان را فقط مستقیماً در
رابط تنظیمات GitHub وارد کنید:

```sh
base64 -w 0 "$HOME/alpha-ai-upload.jks"
```

در مخزن GitHub به مسیر **Settings → Secrets and variables → Actions** بروید
و این پنج مورد را به‌عنوان Repository secrets بسازید:

| نام Secret | مقدار |
| --- | --- |
| `ALPHA_KEYSTORE_BASE64` | خروجی base64 فایل upload keystore |
| `ALPHA_STORE_PASSWORD` | رمز keystore |
| `ALPHA_KEY_PASSWORD` | رمز کلید |
| `ALPHA_KEY_ALIAS` | `alpha-ai-upload` یا alias انتخابی شما |
| `API_BASE_URL` | نشانی عمومی HTTPS backend، بدون `/chat` |

مقادیر را در workflow، command line، issue یا گزارش‌ها چاپ نکنید. workflow
در صورت نبود Secrets متوقف می‌شود و فقط نام موارد ناقص را اعلام می‌کند. فایل
کلید را بعد از decode در فضای موقت runner با مجوز محدود قرار می‌دهد و پس از
اجرا حذف می‌کند؛ کلید خصوصی را در repository نگه نمی‌دارد.

## ۳. بررسی و ساخت AAB و APK امضاشده

ابتدا در GitHub، **Actions → Signed Android release → Run workflow** را اجرا
کنید. پیش از ساخت، workflow به `/health` روی نشانی HTTPS درخواست می‌فرستد؛
سرور باید در پاسخ JSON مقدار `engine` برابر `ALPHA AI 6.0` و `status` برابر
`online` بدهد. اگر Pinggy یا تونل موقت استفاده می‌کنید باید هنگام بررسی و
استفاده از اپ فعال باشد؛ برای انتشار عمومی دامنهٔ پایدار توصیه می‌شود.

workflow آزمون‌های Python و Gradle را اجرا می‌کند، APK و AAB را با همان کلید
می‌سازد، امضای هر دو را بررسی و گواهی‌هایشان را با هم مقایسه می‌کند، سپس
آن‌ها را به‌عنوان Actions artifact بارگذاری می‌کند. در اجرای دستی، GitHub
Release ساخته نمی‌شود.

## ۴. انتشار GitHub Release 6.0

پس از بررسی artifact امضاشده و تکمیل آزمون‌ها، مالک پروژه از نسخهٔ تأییدشده
تگ `v6.0.0` را push می‌کند. workflow با موفقیت دوباره تست و امضا را بررسی
می‌کند و سپس GitHub Release با APK و AAB می‌سازد. اگر هر مرحله شکست بخورد،
Release ایجاد نمی‌شود.

انتشار در Google Play خودکار نیست. بارگذاری و انتشار در Play Console فقط
پس از آماده‌شدن صفحهٔ فروشگاه، سیاست حریم خصوصی و Data safety، و با دسترسی و
تأیید مالک حساب Play Console انجام می‌شود.

## ساخت محلی اختیاری

اگر لازم است فایل را محلی بسازید، نشانی HTTPS و رمزها را فقط در همان نشست
ترمینال تنظیم کنید؛ مقادیر را در تاریخچهٔ فرمان، فایل tracked، یا گزارش
عمومی قرار ندهید:

```sh
cd android-app
export API_BASE_URL="https://نشانی-واقعی-سرور"
export ALPHA_STORE_FILE="$HOME/alpha-ai-upload.jks"
export ALPHA_KEY_ALIAS="alpha-ai-upload"
read -rsp "رمز keystore: " ALPHA_STORE_PASSWORD; echo
read -rsp "رمز کلید: " ALPHA_KEY_PASSWORD; echo
export ALPHA_STORE_PASSWORD ALPHA_KEY_PASSWORD
gradle :app:bundleRelease
unset ALPHA_STORE_PASSWORD ALPHA_KEY_PASSWORD
```

فایل خروجی در این مسیر ساخته می‌شود:

```text
app/build/outputs/bundle/release/app-release.aab
```

خروجی GitHub Actions این workflow امضاشده است؛ artifact workflow قدیمی
`android-build.yml` همچنان unsigned است و برای بارگذاری در Play Console
مناسب نیست.
