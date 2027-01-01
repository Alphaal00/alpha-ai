"""Evaluate ALPHA-LM on held-out teacher examples.

Local metrics are response-token loss and perplexity. An optional, explicitly
configured judge model can additionally score relevance, factuality, and
clarity. A judge score is advisory and does not replace human review.
"""
import argparse
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import torch

from .distill_train import encode_supervised_chunks, read_clean_dataset
from .inference import generate_text, load_model
from .teacher import request_chat_completion


JUDGE_SYSTEM_PROMPT = (
    "You are a strict evaluator of a language-model answer. Compare the answer "
    "to the prompt and reference. Return only a JSON object with integer fields "
    "relevance, factuality, clarity (each 1 to 5), and a short string field "
    "concerns. Do not reward verbosity or unsupported claims."
)


def score_with_judge(base_url, model_name, api_key, prompt, reference, answer):
    request_text = (
        "PROMPT:\n{}\n\nREFERENCE ANSWER:\n{}\n\nALPHA ANSWER:\n{}\n\n"
        "Score the ALPHA answer."
    ).format(prompt, reference, answer)
    content = request_chat_completion(
        base_url, model_name, JUDGE_SYSTEM_PROMPT, request_text,
        api_key=api_key, timeout=90, temperature=0.0, max_tokens=400,
    )
    try:
        result = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError("judge did not return valid JSON") from exc
    scores = {}
    for key in ("relevance", "factuality", "clarity"):
        value = result.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
            raise ValueError("judge score {} must be an integer from 1 to 5".format(key))
        scores[key] = value
    scores["concerns"] = str(result.get("concerns", ""))[:1000]
    return scores


def evaluate(args):
    rows = read_clean_dataset(args.dataset)
    model = load_model(args.checkpoint, device=args.device)
    model.eval()
    device = next(model.parameters()).device
    total_loss = 0.0
    total_tokens = 0
    judge_rows = []
    examples = []

    for row in rows:
        chunks = encode_supervised_chunks(row, model.config.context_length)
        for encoded in chunks:
            inputs = torch.tensor(
                [encoded["input_ids"]], dtype=torch.long, device=device
            )
            targets = torch.tensor(
                [encoded["targets"]], dtype=torch.long, device=device
            )
            with torch.no_grad():
                _, loss = model(inputs, targets)
            count = int((targets != -100).sum().item())
            total_loss += float(loss.item()) * count
            total_tokens += count

        result = {
            "prompt": row["prompt"],
            "reference_response": row["response"],
            "teacher_model": row["model"],
        }
        if args.generate:
            result["alpha_response"] = generate_text(
                model, row["prompt"], max_new_tokens=args.max_new_tokens,
                temperature=args.temperature, top_k=args.top_k,
            )
            if args.judge_base_url:
                try:
                    scores = score_with_judge(
                        args.judge_base_url, args.judge_model,
                        os.environ.get("ALPHA_JUDGE_API_KEY"),
                        row["prompt"], row["response"], result["alpha_response"],
                    )
                    result["judge"] = scores
                    judge_rows.append(scores)
                except (RuntimeError, ValueError) as exc:
                    result["judge_error"] = str(exc)[:500]
        examples.append(result)

    if total_tokens == 0:
        raise ValueError("evaluation data contains no response tokens")
    mean_loss = total_loss / total_tokens
    report = {
        "format": "alpha-lm-evaluation-v1",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "checkpoint": str(args.checkpoint),
        "dataset": str(args.dataset),
        "examples": len(rows),
        "response_tokens": total_tokens,
        "response_token_loss": mean_loss,
        "response_token_perplexity": math.exp(min(mean_loss, 50.0)),
        "judge_model": args.judge_model if args.judge_base_url else None,
        "judge_scored_examples": len(judge_rows),
    }
    if judge_rows:
        report["judge_average"] = {
            key: round(sum(row[key] for row in judge_rows) / len(judge_rows), 3)
            for key in ("relevance", "factuality", "clarity")
        }

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump({"summary": report, "examples": examples}, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(report, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="Evaluate an ALPHA-LM checkpoint")
    parser.add_argument("--dataset", required=True, help="Clean held-out JSONL dataset")
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--output", default="reports/alpha-lm-evaluation.json")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--max-new-tokens", type=int, default=160)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--top-k", type=int, default=40)
    parser.add_argument("--judge-base-url", default="")
    parser.add_argument("--judge-model", default="")
    args = parser.parse_args()
    if args.judge_base_url and not args.judge_model:
        parser.error("--judge-model is required with --judge-base-url")
    if args.max_new_tokens < 0 or args.temperature <= 0 or args.top_k < 0:
        parser.error("generation settings are invalid")
    evaluate(args)


if __name__ == "__main__":
    main()
