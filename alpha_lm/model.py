"""Small decoder-only Transformer language model initialized from scratch.

This is an actual next-token language model, unlike the five-intent MLP in
neural_core.py. It requires PyTorch for training/reference inference. No
pretrained weights, external model APIs, or downloaded tokenizer are used.
"""
from dataclasses import asdict, dataclass

import torch
from torch import nn
from torch.nn import functional as F

from .tokenizer import BOS_ID, EOS_ID, VOCAB_SIZE


@dataclass
class ModelConfig:
    vocab_size: int = VOCAB_SIZE
    context_length: int = 256
    d_model: int = 128
    n_heads: int = 4
    n_layers: int = 4
    dropout: float = 0.1

    def validate(self):
        if self.vocab_size != VOCAB_SIZE:
            raise ValueError("byte tokenizer requires vocab_size=258")
        if self.context_length < 8:
            raise ValueError("context_length must be at least 8")
        if self.d_model < 8 or self.n_heads < 1 or self.d_model % self.n_heads:
            raise ValueError("d_model must be >=8 and divisible by n_heads")
        if self.n_layers < 1:
            raise ValueError("n_layers must be positive")
        if not 0.0 <= self.dropout < 1.0:
            raise ValueError("dropout must be in [0, 1)")


class CausalSelfAttention(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.attention = nn.MultiheadAttention(
            config.d_model, config.n_heads, dropout=config.dropout,
            batch_first=True,
        )
        self.register_buffer(
            "causal_mask",
            torch.triu(torch.ones(config.context_length,
                                  config.context_length, dtype=torch.bool), diagonal=1),
            persistent=False,
        )

    def forward(self, x):
        length = x.size(1)
        mask = self.causal_mask[:length, :length]
        output, _ = self.attention(x, x, x, attn_mask=mask, need_weights=False)
        return output


class TransformerBlock(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.norm_attention = nn.LayerNorm(config.d_model)
        self.attention = CausalSelfAttention(config)
        self.norm_mlp = nn.LayerNorm(config.d_model)
        self.mlp = nn.Sequential(
            nn.Linear(config.d_model, 4 * config.d_model),
            nn.GELU(),
            nn.Linear(4 * config.d_model, config.d_model),
            nn.Dropout(config.dropout),
        )

    def forward(self, x):
        x = x + self.attention(self.norm_attention(x))
        return x + self.mlp(self.norm_mlp(x))


class ALPHALM(nn.Module):
    """Autoregressive Transformer trained to predict the next UTF-8 byte."""

    def __init__(self, config=None):
        super().__init__()
        self.config = config or ModelConfig()
        self.config.validate()
        self.token_embedding = nn.Embedding(self.config.vocab_size, self.config.d_model)
        self.position_embedding = nn.Embedding(
            self.config.context_length, self.config.d_model
        )
        self.blocks = nn.ModuleList(
            [TransformerBlock(self.config) for _ in range(self.config.n_layers)]
        )
        self.final_norm = nn.LayerNorm(self.config.d_model)
        self.output = nn.Linear(self.config.d_model, self.config.vocab_size, bias=False)
        # Weight tying reduces parameter count and keeps one learned token table.
        self.output.weight = self.token_embedding.weight
        self.apply(self._initialize)

    @staticmethod
    def _initialize(module):
        if isinstance(module, (nn.Linear, nn.Embedding)):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if isinstance(module, nn.Linear) and module.bias is not None:
                nn.init.zeros_(module.bias)

    def forward(self, input_ids, targets=None):
        if input_ids.ndim != 2:
            raise ValueError("input_ids must have shape [batch, sequence]")
        if input_ids.size(1) > self.config.context_length:
            raise ValueError("sequence exceeds configured context_length")
        positions = torch.arange(input_ids.size(1), device=input_ids.device)
        x = self.token_embedding(input_ids) + self.position_embedding(positions)[None, :, :]
        for block in self.blocks:
            x = block(x)
        logits = self.output(self.final_norm(x))
        loss = None
        if targets is not None:
            loss = F.cross_entropy(
                logits.reshape(-1, logits.size(-1)), targets.reshape(-1),
                ignore_index=-100,
            )
        return logits, loss

    @torch.no_grad()
    def generate(self, input_ids, max_new_tokens=128, temperature=0.8, top_k=40):
        if temperature <= 0:
            raise ValueError("temperature must be positive")
        if max_new_tokens < 0:
            raise ValueError("max_new_tokens cannot be negative")
        was_training = self.training
        self.eval()
        try:
            for _ in range(max_new_tokens):
                context = input_ids[:, -self.config.context_length:]
                logits, _ = self(context)
                next_logits = logits[:, -1, :] / temperature
                if top_k and top_k > 0:
                    k = min(int(top_k), next_logits.size(-1))
                    threshold = torch.topk(next_logits, k).values[:, [-1]]
                    next_logits = next_logits.masked_fill(next_logits < threshold, -float("inf"))
                next_id = torch.multinomial(torch.softmax(next_logits, dim=-1), num_samples=1)
                input_ids = torch.cat((input_ids, next_id), dim=1)
                if bool(torch.all(next_id == EOS_ID)):
                    break
            return input_ids
        finally:
            self.train(was_training)

    def parameter_count(self):
        return sum(parameter.numel() for parameter in self.parameters())

    def config_dict(self):
        return asdict(self.config)
