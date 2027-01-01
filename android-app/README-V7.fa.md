# اتصال واقعی اندروید به ALPHA CORE 7.1

نسخه توسعه‌ای ۷.۱ شاخه `alpha-v7-foundation` از همان منطق Rust مشترک استفاده می‌کند. مسیر فراخوانی:

`MainActivity → LocalCore → NativeAlphaCore (Java) → alpha_jni (JNI/C++) → libalpha_core_android.so (Rust)`

## ساخت کتابخانه بومی برای ABIها

نیاز است Rust، ابزار `cargo-ndk`، Android SDK، NDK نسخه `27.2.12479018` و CMake نسخه `3.22.1` نصب باشند.

از ریشه مخزن:

```sh
cd core/alpha-android-ffi
cargo ndk -t armeabi-v7a -t arm64-v8a -t x86 -t x86_64 \
  -o ../../android-app/app/src/main/jniLibs --platform 23 build --release --locked
cd ../../android-app
gradle :app:testDebugUnitTest :app:assembleDebug
```

این ABIها شامل معماری ۳۲ بیتی ARM موردنیاز Galaxy A11 و دستگاه‌های جدید ARM64 هستند. اگر کتابخانه بومی در بسته موجود نباشد، برنامه مسیر سازگاری Java را حفظ می‌کند. فرمان‌های یادداشت و خواندن/پاک‌کردن حافظه همچنان در آداپتور Android و SQLite محلی اجرا می‌شوند.

## اعتبار مرحله

ساخت APK آزمایشی و کامپایل JNI در CI بررسی می‌شود. اجرای واقعی روی Galaxy A11، اندازه‌گیری RAM/باتری و آزمون نصب/ارتقا باید روی دستگاه فیزیکی انجام شود. این شاخه نسخه توسعه‌ای است و نسخه منتشرشده ۶.۰.۲ را تغییر نمی‌دهد.
