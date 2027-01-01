//! Small, locally trained intent model. No pretrained weights or network calls.
//! The training corpus is original and deliberately narrow; this is not an LLM.

use std::sync::OnceLock;

const FEATURES: usize = 192;
const HIDDEN: usize = 24;
const CLASSES: usize = 5;
const EPOCHS: usize = 450;
const LABELS: [&str; CLASSES] = ["greeting", "thanks", "identity", "help", "wellbeing"];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LearnedIntent {
    Greeting,
    Thanks,
    Identity,
    Help,
    Wellbeing,
}

impl LearnedIntent {
    fn from_index(index: usize) -> Self {
        match index {
            0 => Self::Greeting,
            1 => Self::Thanks,
            2 => Self::Identity,
            3 => Self::Help,
            _ => Self::Wellbeing,
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Prediction {
    pub intent: LearnedIntent,
    pub confidence: f32,
}

struct Sample {
    text: &'static str,
    label: usize,
}

const DATA: [Sample; 35] = [
    Sample { text: "سلام", label: 0 },
    Sample { text: "سلام آلفا", label: 0 },
    Sample { text: "درود", label: 0 },
    Sample { text: "صبح بخیر", label: 0 },
    Sample { text: "عصر بخیر", label: 0 },
    Sample { text: "شب بخیر", label: 0 },
    Sample { text: "hello", label: 0 },
    Sample { text: "hi there", label: 0 },
    Sample { text: "ممنون", label: 1 },
    Sample { text: "مرسی", label: 1 },
    Sample { text: "سپاسگزارم", label: 1 },
    Sample { text: "خیلی ممنون", label: 1 },
    Sample { text: "متشکرم", label: 1 },
    Sample { text: "thanks", label: 1 },
    Sample { text: "thank you", label: 1 },
    Sample { text: "تو کی هستی", label: 2 },
    Sample { text: "اسمت چیه", label: 2 },
    Sample { text: "نامت چیست", label: 2 },
    Sample { text: "خودت را معرفی کن", label: 2 },
    Sample { text: "تو چی هستی", label: 2 },
    Sample { text: "who are you", label: 2 },
    Sample { text: "what is your name", label: 2 },
    Sample { text: "کمک", label: 3 },
    Sample { text: "راهنما", label: 3 },
    Sample { text: "چه کار می کنی", label: 3 },
    Sample { text: "چه قابلیت هایی داری", label: 3 },
    Sample { text: "چطور استفاده کنم", label: 3 },
    Sample { text: "help", label: 3 },
    Sample { text: "show me instructions", label: 3 },
    Sample { text: "خوبی", label: 4 },
    Sample { text: "حالت چطوره", label: 4 },
    Sample { text: "چطوری", label: 4 },
    Sample { text: "اوضاعت چطوره", label: 4 },
    Sample { text: "how are you", label: 4 },
    Sample { text: "are you okay", label: 4 },
];

fn features(text: &str) -> [f32; FEATURES] {
    let chars: Vec<char> = text.to_lowercase().chars().collect();
    let mut out = [0.0; FEATURES];
    for n in 2..=4 {
        if chars.len() < n { continue; }
        for window in chars.windows(n) {
            let mut hash: u32 = 2_166_136_261;
            for ch in window {
                for byte in (*ch as u32).to_le_bytes() {
                    hash ^= byte as u32;
                    hash = hash.wrapping_mul(16_777_619);
                }
            }
            out[(hash as usize) % FEATURES] += 1.0;
        }
    }
    let norm = out.iter().map(|v| v * v).sum::<f32>().sqrt().max(1.0);
    for value in &mut out { *value /= norm; }
    out
}

struct Model {
    input_hidden: Vec<f32>,
    hidden_bias: Vec<f32>,
    hidden_output: Vec<f32>,
    output_bias: [f32; CLASSES],
}

impl Model {
    fn new() -> Self {
        let mut seed = 0xA17A_2027u32;
        let mut next = || {
            seed ^= seed << 13;
            seed ^= seed >> 17;
            seed ^= seed << 5;
            (seed as f32 / u32::MAX as f32 - 0.5) * 0.16
        };
        let mut model = Self {
            input_hidden: (0..FEATURES * HIDDEN).map(|_| next()).collect(),
            hidden_bias: (0..HIDDEN).map(|_| next()).collect(),
            hidden_output: (0..HIDDEN * CLASSES).map(|_| next()).collect(),
            output_bias: [0.0; CLASSES],
        };
        model.train();
        model
    }

    fn forward(&self, x: &[f32; FEATURES]) -> ([f32; HIDDEN], [f32; CLASSES]) {
        let mut hidden = [0.0; HIDDEN];
        for h in 0..HIDDEN {
            let mut sum = self.hidden_bias[h];
            for i in 0..FEATURES { sum += x[i] * self.input_hidden[i * HIDDEN + h]; }
            hidden[h] = sum.tanh();
        }
        let mut logits = [0.0; CLASSES];
        for c in 0..CLASSES {
            let mut sum = self.output_bias[c];
            for h in 0..HIDDEN { sum += hidden[h] * self.hidden_output[h * CLASSES + c]; }
            logits[c] = sum;
        }
        let max = logits.iter().copied().fold(f32::NEG_INFINITY, f32::max);
        let mut total = 0.0;
        for value in &mut logits { *value = (*value - max).exp(); total += *value; }
        for value in &mut logits { *value /= total.max(f32::MIN_POSITIVE); }
        (hidden, logits)
    }

    fn train(&mut self) {
        let samples: Vec<_> = DATA.iter().map(|s| (features(s.text), s.label)).collect();
        let rate = 0.035;
        for _ in 0..EPOCHS {
            for (x, target) in &samples {
                let (hidden, probabilities) = self.forward(x);
                let mut output_delta = [0.0; CLASSES];
                for c in 0..CLASSES {
                    output_delta[c] = probabilities[c] - if c == *target { 1.0 } else { 0.0 };
                }
                let mut hidden_delta = [0.0; HIDDEN];
                for h in 0..HIDDEN {
                    let mut error = 0.0;
                    for c in 0..CLASSES {
                        error += output_delta[c] * self.hidden_output[h * CLASSES + c];
                    }
                    hidden_delta[h] = error * (1.0 - hidden[h] * hidden[h]);
                }
                for h in 0..HIDDEN {
                    for c in 0..CLASSES {
                        self.hidden_output[h * CLASSES + c] -= rate * hidden[h] * output_delta[c];
                    }
                }
                for c in 0..CLASSES { self.output_bias[c] -= rate * output_delta[c]; }
                for i in 0..FEATURES {
                    for h in 0..HIDDEN {
                        self.input_hidden[i * HIDDEN + h] -= rate * x[i] * hidden_delta[h];
                    }
                }
                for h in 0..HIDDEN { self.hidden_bias[h] -= rate * hidden_delta[h]; }
            }
        }
    }

    fn predict(&self, text: &str) -> Prediction {
        let (_, probabilities) = self.forward(&features(text));
        let (index, confidence) = probabilities.iter().copied().enumerate()
            .max_by(|a, b| a.1.total_cmp(&b.1)).unwrap_or((0, 0.0));
        Prediction { intent: LearnedIntent::from_index(index), confidence }
    }
}

static MODEL: OnceLock<Model> = OnceLock::new();

/// Predict one of five narrow intents using a model trained locally at first use.
pub fn predict(text: &str) -> Prediction {
    MODEL.get_or_init(Model::new).predict(text)
}

/// Human-readable class names, useful for diagnostics and platform adapters.
pub fn label_name(intent: LearnedIntent) -> &'static str {
    LABELS[match intent {
        LearnedIntent::Greeting => 0,
        LearnedIntent::Thanks => 1,
        LearnedIntent::Identity => 2,
        LearnedIntent::Help => 3,
        LearnedIntent::Wellbeing => 4,
    }]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn trains_without_external_weights_and_recognizes_training_examples() {
        for sample in DATA.iter() {
            assert_eq!(predict(sample.text).intent, LearnedIntent::from_index(sample.label));
        }
    }

    #[test]
    fn returns_a_finite_confidence() {
        let result = predict("سلام");
        assert!(result.confidence.is_finite());
        assert!((0.0..=1.0).contains(&result.confidence));
    }

    #[test]
    fn exposes_stable_label_names() {
        assert_eq!(label_name(LearnedIntent::Greeting), "greeting");
        assert_eq!(label_name(LearnedIntent::Wellbeing), "wellbeing");
    }
}
