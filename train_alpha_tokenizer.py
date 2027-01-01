"""Train the ALPHA byte-level BPE tokenizer from explicitly supplied text files."""
import argparse
from alpha_tokenizer import AlphaBPETokenizer, read_training_texts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("corpus", nargs="+", help="UTF-8 text files with licensed training text")
    parser.add_argument("--vocab-size", type=int, default=8192)
    parser.add_argument("--min-frequency", type=int, default=2)
    parser.add_argument("--output", default="alpha_multilingual_tokenizer.json")
    args = parser.parse_args()
    texts = read_training_texts(args.corpus)
    tokenizer = AlphaBPETokenizer.train(
        texts, vocab_size=args.vocab_size, min_frequency=args.min_frequency
    )
    tokenizer.save(args.output)
    print("ALPHA multilingual tokenizer trained.")
    print("Training records:", len(texts))
    print("Vocabulary size:", tokenizer.vocab_size)
    print("Saved:", args.output)


if __name__ == "__main__":
    main()
