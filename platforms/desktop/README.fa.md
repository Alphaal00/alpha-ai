# اتصال دسکتاپ ALPHA AI 7

در Windows، Linux و macOS دو خروجی از هسته مشترک ساخته می‌شود: ابزار CLI و کتابخانه اشتراکی C ABI.

## اجرای ابزار خط فرمان

از ریشه مخزن:

```sh
cargo run --manifest-path core/Cargo.toml --package alpha-core --release --bin alpha-core-cli
```

هر خط ورودی یک پاسخ آفلاین می‌گیرد. برای نمایش نسخه:

```sh
cargo run --manifest-path core/Cargo.toml --package alpha-core --release --bin alpha-core-cli -- --version
```

## ساخت کتابخانه برای برنامه‌های دسکتاپ

```sh
cargo build --manifest-path core/Cargo.toml --package alpha-core-desktop-ffi --release --locked
```

قرارداد در `core/alpha-core/include/alpha_core.h` است. خروجی پیش‌فرض به سیستم‌عامل وابسته است: DLL در Windows، SO در Linux و DYLIB در macOS. برنامه‌های C/C++، C# با P/Invoke و Python با ctypes می‌توانند آن را فراخوانی کنند.

این مرحله هسته قابل اتصال و ابزار خط فرمان را می‌سازد؛ هنوز رابط گرافیکی، نصب‌کننده یا بسته انتشار نهایی دسکتاپ ایجاد نشده است.
