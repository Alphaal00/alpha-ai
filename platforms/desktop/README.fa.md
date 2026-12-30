# اتصال دسکتاپ ALPHA AI 7

هسته Rust به‌صورت کتابخانه و ابزار خط فرمان قابل ساخت برای Windows، Linux و macOS است.

## اجرای ابزار خط فرمان

از ریشه مخزن:

```sh
cargo run --manifest-path core/alpha-core/Cargo.toml --release --bin alpha-core-cli
```

متن را وارد کنید؛ با هر خط یک پاسخ آفلاین دریافت می‌شود. برای خروج از ورودی استاندارد پایان ورودی بفرستید. نسخه:

```sh
cargo run --manifest-path core/alpha-core/Cargo.toml --release --bin alpha-core-cli -- --version
```

## اتصال به برنامه دسکتاپ

کتابخانه `alpha_core` دارای رابط C در `core/alpha-core/include/alpha_core.h` است. پروژه‌های C، C++، C# با P/Invoke، Python با ctypes و سایر زبان‌هایی که FFI دارند می‌توانند کتابخانه متناسب با سیستم‌عامل را لینک کنند.

این مرحله ابزار خط فرمان و مرز C را فراهم می‌کند؛ هنوز رابط گرافیکی دسکتاپ، نصب‌کننده Windows/macOS/Linux یا بسته انتشار نهایی ایجاد نشده است.
