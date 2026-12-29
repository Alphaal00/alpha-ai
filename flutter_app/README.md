# ALPHA AI 6.0 Flutter
رابط مشترک فارسی برای اندروید، iOS و دسکتاپ.

## راه‌اندازی
با Flutter SDK در پوشه flutter_app:
flutter create --platforms=android,ios,windows,linux,macos .
flutter pub get
flutter analyze
flutter test
flutter run

این پوشه در کنار موتور موجود است و هیچ فایل موتور را حذف نمی‌کند.
AlphaEngine قرارداد اتصال به موتور مستقل است. پیاده‌سازی فعلی فقط پیام عدم اتصال نمایش می‌دهد.
برای تولید پاسخ واقعی باید مدل و توکن‌ساز به یک runtime قابل حمل مانند ONNX Runtime یا LiteRT تبدیل شوند و از طریق پل بومی متصل شوند. اتصال هنوز پیاده نشده است.
ساخت iOS نیازمند macOS و Xcode است.
