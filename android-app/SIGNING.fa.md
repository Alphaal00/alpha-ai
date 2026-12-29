# راهنمای امضای انتشار ALPHA AI 6.0.1

این فرایند فقط باید از **کلید انتشار اصلی و موجود مالک** استفاده کند. کلید
جدید نسازید، فایل کلید را جایگزین نکنید و رمزها یا alias آن را تغییر ندهید؛
به‌روزرسانی‌های بعدی باید با همان کلید امضا شوند. فایل keystore، رمزها و
مقدار base64 آن را در Git، issue، پیام‌رسان یا چت قرار ندهید.

## ۱. بررسی کلید اصلی

روی رایانهٔ مورداعتماد مالک، نوع واقعی keystore و alias را با JDK 17 بررسی
کنید. دستور از شما رمز را به‌صورت تعاملی می‌پرسد:

```sh
keytool -list -v -keystore /مسیر/به/کلید-اصلی-مالک
```

نوع `JKS` یا `PKCS12` و alias فعلی را از خروجی `keytool` ببینید و مطمئن شوید
alias انتشار از نوع `PrivateKeyEntry` است. رمز keystore و رمز کلید ممکن است
متفاوت باشند؛ مقادیر فعلی هر دو را نگه دارید. اگر فایل کلید اصلی یا رمزهای
آن در دسترس نیست، ساخت انتشار امضاشده را متوقف کنید و از مالک بخواهید همان
نسخهٔ پشتیبان اصلی را بازیابی کند؛ کلید جایگزین تولید نکنید.

## ۲. تنظیم چهار GitHub Actions Secret

فایل اصلی را روی رایانهٔ خودتان base64 کنید؛ خروجی را فقط مستقیماً در فرم
امن GitHub وارد کنید:

```sh
base64 -w 0 /مسیر/به/کلید-اصلی-مالک
```

در [صفحهٔ ثبت مستقیم Secrets مخزن](https://github.com/MohammadAmin00/alpha-ai/settings/secrets/actions/new)
این چهار Repository secret را بسازید:

| نام Secret | مقدار |
| --- | --- |
| `ALPHA_KEYSTORE_BASE64` | خروجی base64 همان فایل keystore اصلی |
| `ALPHA_STORE_PASSWORD` | رمز فعلی keystore |
| `ALPHA_KEY_PASSWORD` | رمز فعلی کلید خصوصی |
| `ALPHA_KEY_ALIAS` | alias واقعی کلید اصلی |
| `API_BASE_URL` | origin عمومی HTTPS، مانند `https://api.example.com` |

`API_BASE_URL` باید فقط origin سرور باشد؛ مسیرهایی مانند `/chat`، `/health`،
هر مسیر دیگر، query و fragment را وارد نکنید. کلید Groq و تنظیمات Supabase
فقط روی Backend می‌مانند و Secretهای انتشار Android نیستند.

## ۳. ساخت آزمایشی در برابر ساخت انتشار

- **Android build** تست‌های Python و Android debug و release را اجرا می‌کند و
  فقط `app-debug.apk` می‌سازد. artifact آن `alpha-ai-android-debug-ci` است و
  فقط برای آزمایش است؛ AAB انتشار تولید نمی‌کند.
- **Signed Android release** را از **Actions → Signed Android release → Run
  workflow** اجرا کنید. این اجرا Secrets و پاسخ واقعی `GET /health` را بررسی
  می‌کند؛ پاسخ Backend باید HTTP 200، `engine: ALPHA AI 6.0` و `status: online`
  داشته باشد. سپس Python tests و syntax، نوع keystore، هر دو رمز و PrivateKeyEntry
  را اعتبارسنجی می‌کند، تست انتشار Android را اجرا و
  `app-release.apk` و `app-release.aab` را می‌سازد.

پیش از بارگذاری، workflow صحت ساختار AAB، امضای APK با `apksigner`، امضای AAB
با `jarsigner` و تطابق SHA-256 هر دو گواهی با گواهی کلید اصلی مالک را کنترل
می‌کند. فقط در صورت موفقیت تمام کنترل‌ها artifact
`alpha-ai-6.0.1-signed-android` را برای ۳۰ روز بارگذاری می‌کند. جدول نتیجهٔ
مرحله‌ها در خلاصهٔ همان GitHub Actions run ثبت می‌شود. خطاها فقط نام متغیر یا
علت را اعلام می‌کنند؛ مقدار Secret یا رمز در log چاپ نمی‌شود.

## ۴. دریافت فایل‌ها و انتشار در GitHub

از صفحهٔ Actions، اجرای موفق **Signed Android release** را باز کنید و artifact
`alpha-ai-6.0-signed-android` را دانلود کنید. APK برای نصب آزمایشی روی گوشی
است؛ AAB فایل بسته‌بندی انتشار Google Play است و مستقیماً روی گوشی نصب
نمی‌شود.

تا زمانی که workflow موفق نشده و مالک گواهی و هر دو فایل را بررسی و تأیید
نکرده است، تگ انتشار یا GitHub Release نسازید. پس از تأیید مالک، تگ
`v6.0.1` workflow امضاشده را اجرا می‌کند و تنها پس از موفقیت همهٔ بررسی‌ها
GitHub Release با APK و AAB ایجاد می‌شود. انتشار در Google Play خودکار نیست
و به دسترسی و تأیید جداگانهٔ مالک Play Console نیاز دارد.

Application ID برابر `com.mohammadamin.alphaai60`، نام برنامه `ALPHA AI`،
نسخه `6.0.1`، رابط فارسی RTL، Supabase Auth و اتصال Backend حفظ می‌شوند. سرور
باید مستقل از Android روی HTTPS فعال باشد؛ Groq API key هرگز در برنامهٔ
Android قرار نمی‌گیرد.

## ۵. آماده‌سازی و تست داخلی Google Play

این مخزن فقط برنامهٔ Android دارد. فایل AAB برای Google Play است؛ فایل APK
برای نصب مستقیم و بررسی امضاست و برای بارگذاری در Play لازم نیست. انتشار
Apple App Store به برنامهٔ iOS جداگانه و حساب Apple Developer نیاز دارد.

پیش از بارگذاری خودکار:

1. مالک برنامه در Play Console باید برنامه‌ای با شناسهٔ
   `com.mohammadamin.alphaai60` ایجاد و اطلاعات اولیهٔ فروشگاه را تکمیل کند.
2. اولین AAB را یک بار دستی از Play Console بارگذاری کنید، از همان upload key
   استفاده کنید و Play App Signing را فعال کنید. API بارگذاری به برنامه‌ای
   نیاز دارد که قبلاً در Console ساخته و مقداردهی شده باشد.
3. در Google Cloud، Google Play Android Developer API را فعال و service
   account بسازید. آن را در Play Console فقط با دسترسی انتشار موردنیاز برای
   همین برنامه اضافه کنید.
4. در GitHub، Environment با نام `google-play-internal` بسازید و JSON
   credential را به‌عنوان Environment secret با نام
   `PLAY_STORE_SERVICE_ACCOUNT_JSON` ثبت کنید؛ دسترسی deployment آن را فقط به
   شاخهٔ `main` محدود کنید. فایل JSON یا مقدار آن را در مخزن یا گفتگو قرار
   ندهید.
5. از **Actions → Signed Android release → Run workflow**، گزینهٔ
   `publish_internal` را فعال کنید. `version_code` باید از تمام version code
   های قبلی در Play بزرگ‌تر باشد؛ مقدار پیش‌فرض ۲ فقط وقتی درست است که AAB
   فعلی با کد ۱ ابتدا دستی بارگذاری شده باشد.

پس از موفقیت تست داخلی و بررسی مالک، همان نسخه را در Play Console به track
تولیدی ارتقا دهید. در این فرایند همان AAB تست‌شده ارتقا می‌یابد؛ دوباره
ساخته یا بارگذاری نمی‌شود. انتشار عمومی را تا تأیید مالک و تکمیل اطلاعات
فروشگاه انجام ندهید.

`PRIVACY.md` پیش‌نویس است و placeholderهای نام اپراتور، ایمیل تماس، URL عمومی
HTTPS و مدت نگهداری دارد. پیش از هرگونه ارسال به Google Play باید این موارد
با اطلاعات واقعی تکمیل و سیاست حریم خصوصی منتشر شود؛ همچنین فرم Data safety،
رده‌بندی محتوا، توضیحات و تصاویر فروشگاه باید در Play Console تکمیل شوند.
