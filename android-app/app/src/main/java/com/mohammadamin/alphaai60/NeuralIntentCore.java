package com.mohammadamin.alphaai60;

import android.content.ContentValues;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Random;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Tiny on-device intent classifier trained from random initialization. */
final class NeuralIntentCore {
    static final class Prediction {
        final String label;
        final double confidence;
        Prediction(String label, double confidence) {
            this.label = label;
            this.confidence = confidence;
        }
    }

    private static final String[] LABELS = {
            "greeting", "thanks", "identity", "help", "wellbeing"
    };
    private static final String[][] TRAINING = {
            {"سلام","greeting"},{"درود","greeting"},{"صبح بخیر","greeting"},
            {"سلام آلفا","greeting"},{"عصر بخیر","greeting"},{"سلام خوبی","greeting"},
            {"hello","greeting"},{"hi alpha","greeting"},
            {"ممنون","thanks"},{"مرسی","thanks"},{"سپاسگزارم","thanks"},
            {"خیلی ممنون","thanks"},{"تشکر","thanks"},{"thank you","thanks"},
            {"تو کی هستی","identity"},{"اسمت چیه","identity"},
            {"خودت را معرفی کن","identity"},{"درباره خودت بگو","identity"},
            {"who are you","identity"},{"نام تو چیست","identity"},
            {"کمک","help"},{"راهنما","help"},{"چه کارهایی بلدی","help"},
            {"فرمان ها چیست","help"},{"چطور استفاده کنم","help"},
            {"help me","help"},{"راهنمایی کن","help"},
            {"خوبی","wellbeing"},{"حالت چطوره","wellbeing"},
            {"چطوری","wellbeing"},{"اوضاعت چطوره","wellbeing"},
            {"are you okay","wellbeing"},{"حالت خوبه","wellbeing"}
    };
    private static final Pattern WORD = Pattern.compile("[\\p{L}\\p{N}_]+");
    private static final String MODEL_KEY = "intent_model_v1";

    private final SQLiteDatabase database;
    private final List<String> vocabulary = new ArrayList<>();
    private double[][] weights;
    private double[] bias;

    NeuralIntentCore(SQLiteDatabase database) {
        this.database = database;
        if (!load()) {
            trainFromScratch();
            validateTraining();
            save();
        }
    }

    Prediction predict(String text) {
        List<String> words = tokens(text);
        if (words.isEmpty() || words.size() > 12) return null;
        int knownWords = 0;
        for (String word : words) {
            if (vocabulary.contains(word)) knownWords++;
        }
        // Reject mixed or mostly unknown messages instead of guessing an intent.
        if (knownWords == 0 || ((double) knownWords / words.size()) < 0.65) return null;
        double[] input = vectorize(text);
        double norm = 0.0;
        for (double value : input) norm += value * value;
        norm = Math.sqrt(norm);
        if (norm == 0.0) return null;
        for (int i = 0; i < input.length; i++) input[i] /= norm;
        double[] probabilities = softmax(logits(input));
        int best = 0;
        for (int i = 1; i < probabilities.length; i++) {
            if (probabilities[i] > probabilities[best]) best = i;
        }
        return new Prediction(LABELS[best], probabilities[best]);
    }

    private void validateTraining() {
        for (String[] row : TRAINING) {
            Prediction prediction = predict(row[0]);
            if (prediction == null || !row[1].equals(prediction.label)
                    || prediction.confidence < 0.78) {
                throw new IllegalStateException("On-device intent model failed its training self-check.");
            }
        }
        if (predict("کوانتوم چیست") != null) {
            throw new IllegalStateException("Intent model accepted an out-of-vocabulary phrase.");
        }
    }

    private void trainFromScratch() {
        List<String> words = new ArrayList<>();
        for (String[] row : TRAINING) {
            for (String word : tokens(row[0])) {
                if (!words.contains(word)) words.add(word);
            }
        }
        Collections.sort(words);
        vocabulary.addAll(words);
        weights = new double[LABELS.length][vocabulary.size()];
        bias = new double[LABELS.length];
        Random random = new Random(17L);
        for (int k = 0; k < LABELS.length; k++) {
            for (int j = 0; j < vocabulary.size(); j++) {
                weights[k][j] = (random.nextDouble() * 0.16) - 0.08;
            }
        }

        List<double[]> examples = new ArrayList<>();
        for (String[] row : TRAINING) {
            double[] x = vectorize(row[0]);
            double norm = 0.0;
            for (double value : x) norm += value * value;
            norm = Math.sqrt(norm);
            if (norm != 0.0) for (int j = 0; j < x.length; j++) x[j] /= norm;
            int label = labelIndex(row[1]);
            double[] example = new double[x.length + 1];
            System.arraycopy(x, 0, example, 0, x.length);
            example[x.length] = label;
            examples.add(example);
        }

        for (int epoch = 0; epoch < 450; epoch++) {
            Collections.shuffle(examples, random);
            for (double[] example : examples) {
                int target = (int) example[vocabulary.size()];
                double[] x = new double[vocabulary.size()];
                System.arraycopy(example, 0, x, 0, x.length);
                double[] probabilities = softmax(logits(x));
                for (int k = 0; k < LABELS.length; k++) {
                    double error = probabilities[k] - (k == target ? 1.0 : 0.0);
                    for (int j = 0; j < vocabulary.size(); j++) {
                        weights[k][j] -= 0.18 * error * x[j];
                    }
                    bias[k] -= 0.18 * error;
                }
            }
        }
    }

    private double[] vectorize(String text) {
        double[] result = new double[vocabulary.size()];
        List<String> words = tokens(text);
        for (String word : words) {
            int index = vocabulary.indexOf(word);
            if (index >= 0) result[index] += 1.0;
        }
        return result;
    }

    private List<String> tokens(String text) {
        String normalized = text == null ? "" : text.toLowerCase(Locale.ROOT)
                .replace('ي', 'ی').replace('ك', 'ک');
        List<String> result = new ArrayList<>();
        Matcher matcher = WORD.matcher(normalized);
        while (matcher.find()) result.add(matcher.group());
        return result;
    }

    private int labelIndex(String label) {
        for (int i = 0; i < LABELS.length; i++) if (LABELS[i].equals(label)) return i;
        throw new IllegalArgumentException("Unknown training label");
    }

    private double[] logits(double[] input) {
        double[] result = new double[LABELS.length];
        for (int k = 0; k < LABELS.length; k++) {
            result[k] = bias[k];
            for (int j = 0; j < input.length; j++) result[k] += weights[k][j] * input[j];
        }
        return result;
    }

    private double[] softmax(double[] values) {
        double max = values[0];
        for (double value : values) max = Math.max(max, value);
        double total = 0.0;
        double[] result = new double[values.length];
        for (int i = 0; i < values.length; i++) {
            result[i] = Math.exp(values[i] - max);
            total += result[i];
        }
        for (int i = 0; i < result.length; i++) result[i] /= total;
        return result;
    }

    private boolean load() {
        try (Cursor cursor = database.query("model_state", new String[]{"value"},
                "name=?", new String[]{MODEL_KEY}, null, null, null)) {
            if (!cursor.moveToFirst()) return false;
            JSONObject model = new JSONObject(cursor.getString(0));
            if (model.optInt("model_version", -1) != 1
                    || !"bag-of-words-dense-softmax".equals(model.optString("architecture"))) {
                resetModel();
                return false;
            }
            JSONArray words = model.getJSONArray("vocab");
            for (int i = 0; i < words.length(); i++) vocabulary.add(words.getString(i));
            JSONArray rows = model.getJSONArray("weights");
            weights = new double[rows.length()][];
            for (int i = 0; i < rows.length(); i++) {
                JSONArray row = rows.getJSONArray(i);
                weights[i] = new double[row.length()];
                for (int j = 0; j < row.length(); j++) weights[i][j] = row.getDouble(j);
            }
            JSONArray offsets = model.getJSONArray("bias");
            bias = new double[offsets.length()];
            for (int i = 0; i < offsets.length(); i++) bias[i] = offsets.getDouble(i);
            if (weights.length != LABELS.length || bias.length != LABELS.length
                    || vocabulary.isEmpty()) {
                resetModel();
                return false;
            }
            for (double[] row : weights) {
                if (row.length != vocabulary.size()) {
                    resetModel();
                    return false;
                }
                for (double value : row) {
                    if (Double.isNaN(value) || Double.isInfinite(value)) {
                        resetModel();
                        return false;
                    }
                }
            }
            for (double value : bias) {
                if (Double.isNaN(value) || Double.isInfinite(value)) {
                    resetModel();
                    return false;
                }
            }
            return true;
        } catch (Exception ignored) {
            resetModel();
            return false;
        }
    }

    private void resetModel() {
        vocabulary.clear();
        weights = null;
        bias = null;
    }

    private void save() {
        try {
            JSONObject model = new JSONObject();
            JSONArray words = new JSONArray();
            for (String word : vocabulary) words.put(word);
            JSONArray rows = new JSONArray();
            for (double[] row : weights) {
                JSONArray values = new JSONArray();
                for (double value : row) values.put(value);
                rows.put(values);
            }
            JSONArray offsets = new JSONArray();
            for (double value : bias) offsets.put(value);
            model.put("model_version", 1);
            model.put("vocab", words);
            model.put("weights", rows);
            model.put("bias", offsets);
            model.put("architecture", "bag-of-words-dense-softmax");
            model.put("training_examples", TRAINING.length);
            model.put("epochs", 450);
            model.put("seed", 17);
            ContentValues values = new ContentValues();
            values.put("name", MODEL_KEY);
            values.put("value", model.toString());
            database.insertWithOnConflict("model_state", null, values,
                    SQLiteDatabase.CONFLICT_REPLACE);
        } catch (Exception ignored) {
            // Inference remains available for this process; next launch can retrain.
        }
    }
}
