//! ALPHA CORE 7.0: a small, offline-first neural intent engine.
//!
//! The classifier is trained from deterministic random initialization using
//! the examples in this source file. It uses no downloaded weights, external
//! model service, or runtime network connection. It is an intent classifier,
//! not a general-purpose language model.

use jni::objects::{JClass, JString};
use jni::sys::jstring;
use jni::JNIEnv;
use std::collections::{BTreeSet, HashMap, HashSet};
use std::sync::OnceLock;

const LABELS: [&str; 7] = [
    "greeting",
    "thanks",
    "identity",
    "help",
    "wellbeing",
    "farewell",
    "apology",
];

const TRAINING: &[(&str, &str)] = &[
    ("سلام", "greeting"),
    ("درود", "greeting"),
    ("صبح بخیر", "greeting"),
    ("عصر بخیر", "greeting"),
    ("سلام آلفا", "greeting"),
    ("سلام خوبی", "greeting"),
    ("وقت بخیر", "greeting"),
    ("hello", "greeting"),
    ("hi alpha", "greeting"),
    ("ممنون", "thanks"),
    ("مرسی", "thanks"),
    ("سپاسگزارم", "thanks"),
    ("خیلی ممنون", "thanks"),
    ("تشکر", "thanks"),
    ("از تو ممنونم", "thanks"),
    ("thank you", "thanks"),
    ("تو کی هستی", "identity"),
    ("اسمت چیه", "identity"),
    ("خودت را معرفی کن", "identity"),
    ("درباره خودت بگو", "identity"),
    ("نام تو چیست", "identity"),
    ("who are you", "identity"),
    ("کمک", "help"),
    ("راهنما", "help"),
    ("چه کارهایی بلدی", "help"),
    ("فرمان ها چیست", "help"),
    ("چطور استفاده کنم", "help"),
    ("راهنمایی کن", "help"),
    ("help me", "help"),
    ("خوبی", "wellbeing"),
    ("حالت چطوره", "wellbeing"),
    ("چطوری", "wellbeing"),
    ("اوضاعت چطوره", "wellbeing"),
    ("حالت خوبه", "wellbeing"),
    ("are you okay", "wellbeing"),
    ("خداحافظ", "farewell"),
    ("فعلا", "farewell"),
    ("به امید دیدار", "farewell"),
    ("شب بخیر", "farewell"),
    ("goodbye", "farewell"),
    ("bye alpha", "farewell"),
    ("ببخشید", "apology"),
    ("معذرت می خواهم", "apology"),
    ("متاسفم", "apology"),
    ("اشتباه کردم", "apology"),
    ("sorry", "apology"),
];

const TRAINING_EPOCHS: usize = 120;
const LEARNING_RATE: f64 = 0.16;
const MIN_CONFIDENCE: f64 = 0.76;

struct Model {
    vocabulary: Vec<String>,
    word_vocabulary: HashSet<String>,
    weights: Vec<Vec<f64>>,
    bias: Vec<f64>,
}

static MODEL: OnceLock<Model> = OnceLock::new();

fn normalize(text: &str) -> String {
    let mut result = String::with_capacity(text.len());
    for character in text.chars() {
        match character {
            'ي' | 'ى' => result.push('ی'),
            'ك' => result.push('ک'),
            '\u{200c}' | '\u{200d}' => result.push(' '),
            '\u{064b}'..='\u{065f}' | '\u{0670}' => {}
            other => result.extend(other.to_lowercase()),
        }
    }
    result
}

fn tokens(text: &str) -> Vec<String> {
    normalize(text)
        .split(|character: char| !character.is_alphanumeric())
        .filter(|token| !token.is_empty())
        .map(str::to_owned)
        .collect()
}

fn extract_features(text: &str) -> HashMap<String, f64> {
    let words = tokens(text);
    let mut features = HashMap::new();

    for word in &words {
        *features.entry(format!("w:{word}")).or_insert(0.0) += 1.0;

        let mut marked = String::with_capacity(word.len() + 2);
        marked.push('^');
        marked.push_str(word);
        marked.push('$');
        let characters: Vec<char> = marked.chars().collect();
        for size in 2..=4 {
            for window in characters.windows(size) {
                let gram: String = window.iter().collect();
                *features.entry(format!("c{size}:{gram}")).or_insert(0.0) += 1.0;
            }
        }
    }

    for pair in words.windows(2) {
        *features
            .entry(format!("b:{}|{}", pair[0], pair[1]))
            .or_insert(0.0) += 1.0;
    }

    features
}

fn label_index(label: &str) -> usize {
    LABELS
        .iter()
        .position(|candidate| *candidate == label)
        .expect("all training labels must be declared")
}

fn next_random(state: &mut u64) -> f64 {
    *state = state
        .wrapping_mul(6_364_136_223_846_793_005)
        .wrapping_add(1_442_695_040_888_963_407);
    ((*state >> 11) as f64) / ((1_u64 << 53) as f64)
}

fn softmax(logits: &[f64]) -> Vec<f64> {
    let maximum = logits.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let mut probabilities: Vec<f64> = logits
        .iter()
        .map(|value| (value - maximum).exp())
        .collect();
    let total: f64 = probabilities.iter().sum();
    if total > 0.0 {
        for probability in &mut probabilities {
            *probability /= total;
        }
    }
    probabilities
}

impl Model {
    fn train() -> Self {
        let mut feature_set = BTreeSet::new();
        let mut word_vocabulary = HashSet::new();

        for (sentence, _) in TRAINING {
            for word in tokens(sentence) {
                word_vocabulary.insert(word);
            }
            feature_set.extend(extract_features(sentence).into_keys());
        }

        let vocabulary: Vec<String> = feature_set.into_iter().collect();
        let feature_index: HashMap<&str, usize> = vocabulary
            .iter()
            .enumerate()
            .map(|(index, feature)| (feature.as_str(), index))
            .collect();

        let vectorize = |sentence: &str| -> Vec<f64> {
            let mut vector = vec![0.0; vocabulary.len()];
            for (feature, count) in extract_features(sentence) {
                if let Some(index) = feature_index.get(feature.as_str()) {
                    vector[*index] += count;
                }
            }
            let norm = vector.iter().map(|value| value * value).sum::<f64>().sqrt();
            if norm > 0.0 {
                for value in &mut vector {
                    *value /= norm;
                }
            }
            vector
        };

        let examples: Vec<(Vec<f64>, usize)> = TRAINING
            .iter()
            .map(|(sentence, label)| (vectorize(sentence), label_index(label)))
            .collect();

        let mut random_state = 17_u64;
        let mut weights = vec![vec![0.0; vocabulary.len()]; LABELS.len()];
        let bias = vec![0.0; LABELS.len()];
        for row in &mut weights {
            for value in row {
                *value = (next_random(&mut random_state) - 0.5) * 0.10;
            }
        }
        let mut bias = bias;

        let mut order: Vec<usize> = (0..examples.len()).collect();
        for _ in 0..TRAINING_EPOCHS {
            for index in (1..order.len()).rev() {
                let swap_with = (next_random(&mut random_state) * (index + 1) as f64) as usize;
                order.swap(index, swap_with.min(index));
            }

            for example_index in &order {
                let (input, target) = &examples[*example_index];
                let logits: Vec<f64> = weights
                    .iter()
                    .zip(&bias)
                    .map(|(row, offset)| {
                        row.iter()
                            .zip(input)
                            .map(|(weight, value)| weight * value)
                            .sum::<f64>()
                            + offset
                    })
                    .collect();
                let probabilities = softmax(&logits);

                for class_index in 0..LABELS.len() {
                    let expected = if class_index == *target { 1.0 } else { 0.0 };
                    let error = probabilities[class_index] - expected;
                    for (weight, value) in weights[class_index].iter_mut().zip(input) {
                        *weight -= LEARNING_RATE * error * value;
                    }
                    bias[class_index] -= LEARNING_RATE * error;
                }
            }
        }

        Self {
            vocabulary,
            word_vocabulary,
            weights,
            bias,
        }
    }

    fn predict(&self, text: &str) -> Option<(&'static str, f64)> {
        let words = tokens(text);
        if words.is_empty() || words.len() > 12 {
            return None;
        }

        let known_words = words
            .iter()
            .filter(|word| self.word_vocabulary.contains(*word))
            .count();
        if known_words == 0 || known_words * 2 < words.len() {
            return None;
        }

        let features = extract_features(text);
        let mut input = vec![0.0; self.vocabulary.len()];
        let feature_index: HashMap<&str, usize> = self
            .vocabulary
            .iter()
            .enumerate()
            .map(|(index, feature)| (feature.as_str(), index))
            .collect();

        for (feature, count) in features {
            if let Some(index) = feature_index.get(feature.as_str()) {
                input[*index] += count;
            }
        }

        let norm = input.iter().map(|value| value * value).sum::<f64>().sqrt();
        if norm == 0.0 {
            return None;
        }
        for value in &mut input {
            *value /= norm;
        }

        let logits: Vec<f64> = self
            .weights
            .iter()
            .zip(&self.bias)
            .map(|(row, offset)| {
                row.iter()
                    .zip(&input)
                    .map(|(weight, value)| weight * value)
                    .sum::<f64>()
                    + offset
            })
            .collect();
        let probabilities = softmax(&logits);
        let (best_index, confidence) = probabilities
            .iter()
            .enumerate()
            .max_by(|left, right| left.1.total_cmp(right.1))
            .map(|(index, probability)| (index, *probability))?;

        if confidence < MIN_CONFIDENCE {
            return None;
        }
        Some((LABELS[best_index], confidence))
    }
}

fn model() -> &'static Model {
    MODEL.get_or_init(Model::train)
}

fn reply_for_intent(intent: &str) -> &'static str {
    match intent {
        "greeting" => "سلام! من ALPHA CORE 7.0 هستم؛ موتور محلی Rust فعال است.",
        "thanks" => "خواهش می‌کنم.",
        "identity" => "من ALPHA AI هستم؛ هسته محلی من از Rust و یک طبقه‌بند عصبی کوچکِ آموزش‌دیده از ابتدا استفاده می‌کند. این مدل هنوز زبان‌ساز عمومی نیست.",
        "help" => "فرمان‌های آفلاین: یادداشت <متن>، حافظه، وضعیت، کمک و پاک کردن حافظه.",
        "wellbeing" => "هسته محلی فعال است و حافظه SQLite دستگاه در دسترس است.",
        "farewell" => "خدانگهدار؛ هسته محلی برای اجرای بعدی آماده می‌ماند.",
        "apology" => "اشکالی ندارد. می‌توانیم ادامه بدهیم.",
        _ => "",
    }
}

pub fn predict_intent(text: &str) -> Option<(&'static str, f64)> {
    model().predict(text)
}

pub fn respond(text: &str) -> Option<&'static str> {
    let (intent, confidence) = predict_intent(text)?;
    if confidence < MIN_CONFIDENCE {
        return None;
    }
    Some(reply_for_intent(intent))
}

#[no_mangle]
pub extern "system" fn Java_com_mohammadamin_alphaai60_NativeAlphaCore_nativeRespond(
    mut env: JNIEnv,
    _class: JClass,
    input: JString,
) -> jstring {
    let input: String = match env.get_string(&input) {
        Ok(value) => value.into(),
        Err(_) => return std::ptr::null_mut(),
    };
    let answer = respond(&input).unwrap_or("");
    match env.new_string(answer) {
        Ok(value) => value.into_raw(),
        Err(_) => std::ptr::null_mut(),
    }
}

#[no_mangle]
pub extern "system" fn Java_com_mohammadamin_alphaai60_NativeAlphaCore_nativeVersion(
    mut env: JNIEnv,
    _class: JClass,
) -> jstring {
    match env.new_string("ALPHA CORE 7.0 / Rust / offline") {
        Ok(value) => value.into_raw(),
        Err(_) => std::ptr::null_mut(),
    }
}

#[cfg(test)]
mod tests {
    use super::{predict_intent, respond};

    #[test]
    fn trains_from_random_initialization_and_recognizes_each_intent() {
        let examples = [
            ("سلام آلفا", "greeting"),
            ("از تو ممنونم", "thanks"),
            ("خودت را معرفی کن", "identity"),
            ("راهنمایی کن", "help"),
            ("حالت خوبه", "wellbeing"),
            ("خداحافظ", "farewell"),
            ("متاسفم", "apology"),
        ];
        for (text, expected) in examples {
            let (actual, confidence) = predict_intent(text).expect(text);
            assert_eq!(actual, expected, "input: {text}");
            assert!(confidence >= 0.76, "confidence for {text}: {confidence}");
        }
    }

    #[test]
    fn unknown_subject_is_not_forced_into_an_intent() {
        assert!(predict_intent("کوانتوم فوتونیک").is_none());
    }

    #[test]
    fn response_is_local_and_nonempty_for_supported_intents() {
        assert!(respond("سلام").unwrap().contains("ALPHA CORE 7.0"));
    }
}
