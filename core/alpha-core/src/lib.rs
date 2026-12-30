//! ALPHA CORE 7: small, dependency-free shared processing foundation.
//! Platform UI, storage and lifecycle are deliberately kept in platform adapters.

pub const CORE_VERSION: &str = "7.0.0";

/// Deterministic, offline-safe baseline. This is not represented as a
/// general-purpose language model; richer capabilities are added behind the
/// same stable interface after evaluation.
pub fn process_text(input: &str) -> String {
    let clean = normalize(input);
    if clean.is_empty() {
        return "پیام خالی است.".to_owned();
    }
    match clean.as_str() {
        "سلام" | "درود" | "hello" | "hi" => {
            "سلام! من ALPHA CORE 7 هستم؛ هسته مشترک و آفلاین.".to_owned()
        }
        "وضعیت" | "status" => {
            "ALPHA CORE 7.0.0: فعال\nپردازش: محلی و آفلاین\nهسته مشترک چندسکویی: فعال".to_owned()
        }
        "کمک" | "راهنما" | "help" => {
            "فرمان‌های پایه: سلام، وضعیت، کمک. حافظه و رابط کاربری توسط آداپتور هر پلتفرم ارائه می‌شوند.".to_owned()
        }
        "تو کی هستی" | "اسمت چیه" | "who are you" => {
            "من ALPHA AI هستم؛ هسته پردازشی مشترک نسخه ۷.".to_owned()
        }
        _ => "پیام دریافت شد؛ این قابلیت هنوز در هسته پایه نسخه ۷ پیاده‌سازی نشده است.".to_owned(),
    }
}

fn normalize(input: &str) -> String {
    input.trim().to_lowercase()
        .replace('ي', "ی")
        .replace('ك', "ک")
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn responds_to_persian_greeting() {
        assert!(process_text("  سلام  ").starts_with("سلام!"));
    }

    #[test]
    fn normalizes_arabic_yah_and_kaf() {
        assert!(process_text("وضعيت").contains("ALPHA CORE 7"));
        assert!(process_text("کمك").contains("فرمان‌های پایه"));
    }

    #[test]
    fn reports_unknown_capability_without_fabrication() {
        assert!(process_text("یک موضوع ناشناخته").contains("هنوز"));
    }

    #[test]
    fn exposes_stable_version() {
        assert_eq!(CORE_VERSION, "7.0.0");
    }
}
