"""Train and save the experimental ALPHA character language model."""
from alpha_lm import DEFAULT_MODEL, read_corpus, save, train

if __name__ == "__main__":
    corpus = read_corpus()
    model = train(corpus, epochs=8)
    save(model)
    print("ALPHA experimental character model trained from random initialization")
    print("Architecture:", model["architecture"])
    print("Training characters:", model["training_characters"])
    print("Epochs:", model["epochs"])
    print("Saved:", DEFAULT_MODEL)
