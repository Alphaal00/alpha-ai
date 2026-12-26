# ساخت کلید امضا و AAB برای Google Play

کلید امضا را روی رایانهٔ خودتان بسازید و نگه دارید. فایل keystore و رمزهایش
را در مخزن Git، پیام‌رسان یا چت ارسال نکنید. برای اپ جدید، در Play Console از
**Google Play App Signing** استفاده کنید و این کلید را به‌عنوان upload key
نگه دارید.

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

## ۲. ساخت AAB امضاشده

ابتدا نشانی واقعی HTTPS سرور را تنظیم کنید. سپس رمزها را به‌صورت مخفی در
همین نشست ترمینال وارد کنید؛ آن‌ها را در تاریخچهٔ فرمان قرار ندهید:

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

پیش از بارگذاری، مطمئن شوید سرور عمومی HTTPS، سیاست حریم خصوصی نهایی، صفحهٔ
فروشگاه و فرم Data safety آماده‌اند. فایل ساخته‌شدهٔ GitHub Actions امضای
انتشار ندارد و برای بارگذاری در Play Console مناسب نیست.
