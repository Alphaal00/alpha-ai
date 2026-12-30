# اتصال iOS و iPadOS به ALPHA CORE 7

فایل `AlphaCoreAdapter.swift` مرز Swift را برای ABI مشترک Rust فراهم می‌کند. خروجی مخصوص Apple از نوع کتابخانه ایستا است؛ خروجی پویا مخصوص Android در crate جداگانه ساخته می‌شود.

## ساخت XCFramework دستگاه و شبیه‌ساز

روی macOS با Xcode و Rust نصب‌شده، از ریشه مخزن اجرا کنید:

```sh
bash platforms/apple/build_xcframework.sh
```

این اسکریپت دو هدف `aarch64-apple-ios` و `aarch64-apple-ios-sim` را می‌سازد و فایل `platforms/apple/build/AlphaCore.xcframework` را تولید می‌کند. هدر C در `core/alpha-core/include/alpha_core.h` قرار دارد.

در پروژه Xcode، فایل Swift را به target برنامه اضافه کنید و XCFramework تولیدشده را به بخش Frameworks, Libraries, and Embedded Content اضافه کنید. نسخه کامل برنامه، رابط کاربری، امضای اپل، IPA و انتشار App Store هنوز در این مرحله ساخته نشده‌اند.
