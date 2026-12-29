"""Train ALPHA's small offline neural core from random initialization."""
import argparse
from alpha_local_core import LocalNeuralCore, DEFAULT_WEIGHTS
parser=argparse.ArgumentParser(description="Train ALPHA local neural core")
parser.add_argument("--epochs",type=int,default=700)
parser.add_argument("--output",default=str(DEFAULT_WEIGHTS))
args=parser.parse_args()
model=LocalNeuralCore.train(epochs=args.epochs)
model.save(args.output)
print(f"TRAINED: {len(model.vocabulary)} input features, {len(model.labels)} intents")
print(f"WEIGHTS: {args.output}")
for phrase in ("سلام","تو کی هستی","وضعیت","ممنون"):
    print(f"{phrase} => {model.predict(phrase)}")
