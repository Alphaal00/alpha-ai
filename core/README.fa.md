# هسته مشترک ALPHA AI 7.1

این workspace پایه پردازشی مشترک نسخه ۷.۱ را نگه می‌دارد. منطق اصلی در `alpha-core` و آداپتورهای ABI در crateهای مخصوص هر سیستم‌عامل قرار دارند.

## ساختار

- `alpha-core`: منطق پردازش فارسی مشترک، بدون وابستگی به سرویس مدل زبانی ابری.
- `alpha-android-ffi`: کتابخانه پویا برای Android و JNI.
- `alpha-apple-ffi`: کتابخانه ایستا برای iOS/iPadOS.
- `alpha-desktop-ffi`: کتابخانه پویا برای Windows، Linux و macOS.
- `alpha-core/src/bin/alpha-core-cli.rs`: ابزار خط فرمان دسکتاپ.

## آزمون و ساخت

از ریشه مخزن:

```sh
cargo test --manifest-path core/Cargo.toml --workspace --locked
cargo build --manifest-path core/Cargo.toml --package alpha-core --release --locked --bin alpha-core-cli
```

لایه‌های نهایی دستگاه:
- Android: `cargo-ndk` به همراه Android NDK و CMake؛ راهنما در `android-app/README-V7.fa.md`.
- Apple: `bash platforms/apple/build_xcframework.sh`.
- Desktop: crate پویا و CLI در ماتریس CI برای Windows/Linux/macOS ساخته می‌شوند.

## محدودیت صادقانه مرحله اول

این نسخه پایه، نرمال‌سازی فارسی و چند پاسخ/فرمان آزمایشی را اجرا می‌کند. هنوز مدل زبانی عمومی، آموزش شبکه عصبی نسخه ۷.۱، رابط کامل iOS و دسکتاپ، نصب‌کننده‌ها و نسخه انتشار فروشگاهی تولید نشده‌اند. تا تکمیل تست دستگاه واقعی، اندازه‌گیری مصرف منابع و ساخت بسته نهایی، پشتیبانی نهایی هر پلتفرم تأییدشده محسوب نمی‌شود.

## بهینه‌سازی هدف

- هسته بدون وابستگی خارجی و حجم کم؛
- ورودی/خروجی بافرمحور در مرز C؛
- جداسازی رابط، چرخه‌عمر و ذخیره‌سازی در آداپتور سیستم‌عامل؛
- آزمون روی گوشی کم‌حافظه مانند Galaxy A11؛
- اندازه‌گیری RAM، زمان پاسخ، مصرف باتری و اندازه بسته پیش از انتشار.
