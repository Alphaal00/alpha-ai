"""Train ALPHA's tiny neural intent model from scratch."""
from neural_core import MODEL_PATH, save_model, train

if __name__ == "__main__":
    model = train()
    save_model(model)
    print("ALPHA neural core trained from random initialization")
    print("Architecture:", model["architecture"])
    print("Examples:", model["training_examples"])
    print("Epochs:", model["epochs"])
    print("Saved:", MODEL_PATH)
