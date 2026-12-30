# اتصال iOS و iPadOS به ALPHA CORE 7

فایل `AlphaCoreAdapter.swift` مرز Swift را برای همان ABI مشترک Rust فراهم می‌کند. در پروژه Xcode:

1. فایل Swift را به target برنامه اضافه کنید.
2. کتابخانه ایستا `libalpha_core.a` را برای معماری دستگاه و شبیه‌ساز بسازید.
3. هدر `core/alpha-core/include/alpha_core.h` را در مسیر هدرها قرار دهید و کتابخانه را در Link Binary With Libraries لینک کنید.
4. هنگام توزیع، کتابخانه device و simulator را در XCFramework قرار دهید.

## ساخت کتابخانه برای دستگاه و شبیه‌ساز

روی macOS با Xcode و Rust نصب‌شده:

```sh
rustup target add aarch64-apple-ios aarch64-apple-ios-sim
cargo build --manifest-path core/alpha-core/Cargo.toml --release --target aarch64-apple-ios
cargo build --manifest-path core/alpha-core/Cargo.toml --release --target aarch64-apple-ios-sim
```

خروجی هر معماری در مسیر `core/alpha-core/target/<triple>/release/libalpha_core.a` ساخته می‌شود.

این پوشه آداپتور Swift را فراهم می‌کند؛ هنوز پروژه کامل Xcode، رابط کاربری iOS، امضای اپل، بسته IPA یا انتشار App Store ساخته نشده است.
