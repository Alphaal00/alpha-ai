//! ALPHA CORE 7: shared, deterministic and offline-first processing engine.
//!
//! This crate contains platform-neutral language normalization and intent
//! routing. Persistent memory remains behind each platform's SQLite adapter;
//! this core does not claim to be a general-purpose generative language model.

pub const CORE_VERSION: &str = "7.0.0";
pub const MAX_INPUT_BYTES: usize = 1_048_576;

pub mod neural;

/// Intents currently recognized by the offline baseline engine.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Intent {
    Empty,
    Greeting,
    Thanks,
    Identity,
    Help,
    Status,
    Wellbeing,
    Unknown,
}

/// Normalize common Persian/Arabic keyboard variants and punctuation before
/// routing. The original input is never modified by this function.
pub fn normalize_text(input: &str) -> String {
    let mapped: String = input
        .trim()
        .chars()
        .filter(|ch| *ch != '\u{0640}' && !('\u{064B}'..='\u{065F}').contains(ch))
        .map(|ch| match ch {
            'ي' | 'ى' => 'ی',
            'ك' => 'ک',
            '؟' | '!' | '！' | '.' | '،' | ',' | '؛' | ';' | ':' => ' ',
            other => other,
        })
        .collect();

    mapped
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
        .to_lowercase()
}

/// Classify a message into a stable, testable intent without network access.
pub fn classify_intent(input: &str) -> Intent {
    if input.trim().is_empty() {
        return Intent::Empty;
    }

    let clean = normalize_text(input);
    if clean.is_empty() {
        return Intent::Empty;
    }

    if matches!(clean.as_str(), "وضعیت" | "وضعیت هسته" | "status") {
        return Intent::Status;
    }

    if matches!(
        clean.as_str(),
        "کمک" | "راهنما" | "help" | "چه کار می کنی" | "چه کارهایی بلدی"
    ) {
        return Intent::Help;
    }

    if clean.starts_with("سلام")
        || matches!(
            clean.as_str(),
            "درود" | "صبح بخیر" | "عصر بخیر" | "شب بخیر" | "hello" | "hi" | "hey"
        )
    {
        return Intent::Greeting;
    }

    if matches!(
        clean.as_str(),
        "ممنون" | "مرسی" | "سپاس" | "سپاسگزارم" | "متشکرم" | "thanks" | "thank you"
    ) {
        return Intent::Thanks;
    }

    if matches!(
        clean.as_str(),
        "خوبی" | "حالت چطوره" | "چطوری" | "how are you"
    ) {
        return Intent::Wellbeing;
    }

    if clean.contains("تو کی هستی")
        || clean.contains("اسمت چیه")
        || clean.contains("نامت چیست")
        || matches!(clean.as_str(), "who are you" | "what is your name")
    {
        return Intent::Identity;
    }

    let learned = neural::predict(&clean);
    if learned.confidence >= 0.62 {
        return match learned.intent {
            neural::LearnedIntent::Greeting => Intent::Greeting,
            neural::LearnedIntent::Thanks => Intent::Thanks,
            neural::LearnedIntent::Identity => Intent::Identity,
            neural::LearnedIntent::Help => Intent::Help,
            neural::LearnedIntent::Wellbeing => Intent::Wellbeing,
        };
    }

    Intent::Unknown
}

/// Process one message using only the local shared core.
pub fn process_text(input: &str) -> String {
    match classify_intent(input) {
        Intent::Empty => "پیام خالی است.".to_owned(),
        Intent::Greeting => {
            "سلام! من ALPHA CORE 7 هستم؛ هسته مشترک و آفلاین ALPHA AI.".to_owned()
        }
        Intent::Thanks => "خواهش می‌کنم.".to_owned(),
        Intent::Identity => {
            "من ALPHA AI هستم؛ هسته پردازشی مشترک نسخه ۷ با پردازش محلی و آفلاین.".to_owned()
        }
        Intent::Help => {
            "قابلیت‌های فعلی هسته: گفت‌وگوی پایه آفلاین، تشخیص نیت فارسی و انگلیسی، و نرمال‌سازی متن. حافظه دائمی از طریق آداپتور SQLite هر پلتفرم مدیریت می‌شود.".to_owned()
        }
        Intent::Status => {
            "ALPHA CORE 7.0.0: فعال\nپردازش: محلی و آفلاین\nتشخیص نیت پایه: فعال\nهسته مشترک چندسکویی: فعال".to_owned()
        }
        Intent::Wellbeing => {
            "هسته محلی فعال است. من آماده پردازش پیام‌های پایه به‌صورت آفلاین هستم.".to_owned()
        }
        Intent::Unknown => {
            "پیام دریافت شد؛ اما قابلیت پاسخ‌گویی به این موضوع هنوز در هسته آفلاین نسخه ۷ پیاده‌سازی نشده است.".to_owned()
        }
    }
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
        assert_eq!(normalize_text("وضعيت"), "وضعیت");
        assert_eq!(normalize_text("کمك"), "کمک");
        assert_eq!(classify_intent("وضعيت"), Intent::Status);
        assert_eq!(classify_intent("کمك"), Intent::Help);
    }

    #[test]
    fn normalizes_punctuation_and_repeated_whitespace() {
        assert_eq!(normalize_text("  سلام،   آلفا؟  "), "سلام آلفا");
        assert_eq!(classify_intent("سلام، آلفا!"), Intent::Greeting);
    }

    #[test]
    fn ignores_arabic_tatweel_and_diacritics() {
        assert_eq!(normalize_text("سَــــلام"), "سلام");
        assert_eq!(classify_intent("سَــــلام"), Intent::Greeting);
    }

    #[test]
    fn classifies_english_basics_case_insensitively() {
        assert_eq!(classify_intent("HELLO"), Intent::Greeting);
        assert_eq!(classify_intent("Thank You"), Intent::Thanks);
        assert_eq!(classify_intent("STATUS"), Intent::Status);
    }

    #[test]
    fn classifies_persian_identity_and_wellbeing() {
        assert_eq!(classify_intent("تو کی هستی؟"), Intent::Identity);
        assert_eq!(classify_intent("حالت چطوره؟"), Intent::Wellbeing);
    }

    #[test]
    fn handles_empty_and_whitespace_only_input() {
        assert_eq!(classify_intent(""), Intent::Empty);
        assert_eq!(classify_intent("   \n\t "), Intent::Empty);
        assert_eq!(process_text("   "), "پیام خالی است.");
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
