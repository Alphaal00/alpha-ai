"""Train a small ALPHA Transformer prototype on a supplied licensed text corpus."""
import argparse
import numpy as np
from alpha_tokenizer import AlphaBPETokenizer, read_training_texts
from alpha_transformer import AlphaTransformer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("corpus", nargs="+")
    parser.add_argument("--vocab-size", type=int, default=384)
    parser.add_argument("--context-size", type=int, default=32)
    parser.add_argument("--d-model", type=int, default=32)
    parser.add_argument("--d-ff", type=int, default=64)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--output", default="alpha_transformer_prototype.json")
    args = parser.parse_args()
    if args.steps < 1:
        parser.error("--steps must be positive")
    texts = read_training_texts(args.corpus)
    tokenizer = AlphaBPETokenizer.train(texts, vocab_size=args.vocab_size)
    stream = [token for text in texts for token in tokenizer.encode(text) + [10]]
    if len(stream) <= args.context_size:
        parser.error("corpus is too small for the selected context size")
    model = AlphaTransformer(tokenizer.vocab_size, args.context_size, args.d_model, args.d_ff)
    rng = np.random.default_rng(19)
    losses = []
    for _ in range(args.steps):
        starts = rng.integers(0, len(stream) - args.context_size, size=8)
        x = np.asarray([stream[s:s + args.context_size] for s in starts])
        y = np.asarray([stream[s + 1:s + args.context_size + 1] for s in starts])
        losses.append(model.train_step(x, y, learning_rate=0.003))
    model.save(args.output)
    print("Prototype training complete; this is not a production LLM.")
    print("steps:", args.steps, "initial_loss:", round(losses[0], 5),
          "final_loss:", round(losses[-1], 5), "vocab:", tokenizer.vocab_size)
    print("saved:", args.output)


if __name__ == "__main__":
    main()
