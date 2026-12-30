"""ALPHA-LM v2: an original decoder-only Transformer language model.

The architecture uses pre-RMSNorm, rotary position embeddings (RoPE),
grouped-query causal attention, SwiGLU feed-forward blocks, and tied token
embeddings. Parameters are initialized from scratch; no external model weights
or inference APIs are used.
"""
from dataclasses import asdict, dataclass
import math

import torch
from torch import nn
from torch.nn import functional as F

from .tokenizer import EOS_ID, BASE_VOCAB_SIZE


@dataclass
class ModelConfig:
    vocab_size: int = BASE_VOCAB_SIZE
    context_length: int = 512
    d_model: int = 256
    n_heads: int = 8
    n_kv_heads: int = 2
    n_layers: int = 6
    ffn_multiplier: float = 2.667
    dropout: float = 0.0
    rope_theta: float = 10000.0
    norm_eps: float = 1e-6

    def validate(self):
        if self.vocab_size < BASE_VOCAB_SIZE:
            raise ValueError(
                f"vocab_size must be at least {BASE_VOCAB_SIZE} "
                "for the ALPHA byte-fallback tokenizer"
            )
        if self.context_length < 8:
            raise ValueError("context_length must be at least 8")
        if self.d_model < 8 or self.n_heads < 1 or self.d_model % self.n_heads:
            raise ValueError("d_model must be >=8 and divisible by n_heads")
        if self.n_kv_heads < 1 or self.n_heads % self.n_kv_heads:
            raise ValueError("n_kv_heads must divide n_heads")
        if (self.d_model // self.n_heads) % 2:
            raise ValueError("head dimension must be even for rotary embeddings")
        if self.n_layers < 1 or self.ffn_multiplier <= 0:
            raise ValueError("n_layers and ffn_multiplier must be positive")
        if not 0.0 <= self.dropout < 1.0:
            raise ValueError("dropout must be in [0, 1)")
        if self.rope_theta <= 0 or self.norm_eps <= 0:
            raise ValueError("rope_theta and norm_eps must be positive")


class RMSNorm(nn.Module):
    def __init__(self, width, eps=1e-6):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(width))
        self.eps = eps

    def forward(self, x):
        variance = x.float().pow(2).mean(dim=-1, keepdim=True)
        normalized = x * torch.rsqrt(variance + self.eps).to(dtype=x.dtype)
        return normalized * self.weight


def apply_rope(q, k, theta):
    """Apply rotary position embeddings to [batch, heads, time, head_dim]."""
    length, dim = q.size(-2), q.size(-1)
    inv_freq = 1.0 / (
        theta ** (torch.arange(0, dim, 2, device=q.device, dtype=torch.float32) / dim)
    )
    positions = torch.arange(length, device=q.device, dtype=torch.float32)
    frequencies = torch.outer(positions, inv_freq)
    angles = torch.cat((frequencies, frequencies), dim=-1)
    cos = angles.cos().to(dtype=q.dtype)[None, None, :, :]
    sin = angles.sin().to(dtype=q.dtype)[None, None, :, :]

    def rotate(x):
        half = dim // 2
        rotated = torch.cat((-x[..., half:], x[..., :half]), dim=-1)
        return x * cos + rotated * sin

    return rotate(q), rotate(k)


class CausalSelfAttention(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.n_heads = config.n_heads
        self.n_kv_heads = config.n_kv_heads
        self.head_dim = config.d_model // config.n_heads
        self.rope_theta = config.rope_theta
        self.dropout = config.dropout
        self.q_proj = nn.Linear(config.d_model, self.n_heads * self.head_dim, bias=False)
        self.k_proj = nn.Linear(config.d_model, self.n_kv_heads * self.head_dim, bias=False)
        self.v_proj = nn.Linear(config.d_model, self.n_kv_heads * self.head_dim, bias=False)
        self.out_proj = nn.Linear(config.d_model, config.d_model, bias=False)

    def forward(self, x):
        batch, length, _ = x.shape
        q = self.q_proj(x).view(batch, length, self.n_heads, self.head_dim).transpose(1, 2)
        k = self.k_proj(x).view(batch, length, self.n_kv_heads, self.head_dim).transpose(1, 2)
        v = self.v_proj(x).view(batch, length, self.n_kv_heads, self.head_dim).transpose(1, 2)
        q, k = apply_rope(q, k, self.rope_theta)
        if self.n_kv_heads != self.n_heads:
            repeats = self.n_heads // self.n_kv_heads
            k = k.repeat_interleave(repeats, dim=1)
            v = v.repeat_interleave(repeats, dim=1)
        output = F.scaled_dot_product_attention(
            q, k, v, dropout_p=self.dropout if self.training else 0.0,
            is_causal=True,
        )
        output = output.transpose(1, 2).contiguous().view(batch, length, -1)
        return self.out_proj(output)


class SwiGLU(nn.Module):
    def __init__(self, width, multiplier, dropout):
        super().__init__()
        hidden = int((width * multiplier + 63) // 64 * 64)
        self.gate = nn.Linear(width, hidden, bias=False)
        self.up = nn.Linear(width, hidden, bias=False)
        self.down = nn.Linear(hidden, width, bias=False)
        self.dropout = nn.Dropout(dropout)

    def forward(self, x):
        return self.dropout(self.down(F.silu(self.gate(x)) * self.up(x)))


class TransformerBlock(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.attention_norm = RMSNorm(config.d_model, config.norm_eps)
        self.attention = CausalSelfAttention(config)
        self.ffn_norm = RMSNorm(config.d_model, config.norm_eps)
        self.mlp = SwiGLU(config.d_model, config.ffn_multiplier, config.dropout)

    def forward(self, x):
        x = x + self.attention(self.attention_norm(x))
        return x + self.mlp(self.ffn_norm(x))


class ALPHALM(nn.Module):
    """Autoregressive ALPHA-native model predicting the next token."""

    def __init__(self, config=None):
        super().__init__()
        self.config = config or ModelConfig()
        self.config.validate()
        self.token_embedding = nn.Embedding(self.config.vocab_size, self.config.d_model)
        self.blocks = nn.ModuleList(
            [TransformerBlock(self.config) for _ in range(self.config.n_layers)]
        )
        self.final_norm = RMSNorm(self.config.d_model, self.config.norm_eps)
        self.output = nn.Linear(self.config.d_model, self.config.vocab_size, bias=False)
        self.output.weight = self.token_embedding.weight
        self.apply(self._initialize)
        for module in self.modules():
            if isinstance(module, RMSNorm):
                nn.init.ones_(module.weight)

    @staticmethod
    def _initialize(module):
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(self, input_ids, targets=None):
        if input_ids.ndim != 2:
            raise ValueError("input_ids must have shape [batch, sequence]")
        if input_ids.size(1) > self.config.context_length:
            raise ValueError("sequence exceeds configured context_length")
        if input_ids.numel() and (
            int(input_ids.min()) < 0 or int(input_ids.max()) >= self.config.vocab_size
        ):
            raise ValueError("input token ID is outside the vocabulary")
        x = self.token_embedding(input_ids)
        for block in self.blocks:
            x = block(x)
        logits = self.output(self.final_norm(x))
        loss = None
        if targets is not None:
            if targets.shape != input_ids.shape:
                raise ValueError("targets must have the same shape as input_ids")
            loss = F.cross_entropy(
                logits.reshape(-1, logits.size(-1)), targets.reshape(-1),
                ignore_index=-100,
            )
        return logits, loss

    @torch.no_grad()
    def generate(self, input_ids, max_new_tokens=128, temperature=0.8,
                 top_k=40, top_p=1.0):
        if temperature <= 0:
            raise ValueError("temperature must be positive")
        if max_new_tokens < 0:
            raise ValueError("max_new_tokens cannot be negative")
        if not 0 < top_p <= 1:
            raise ValueError("top_p must be in (0, 1]")
        was_training = self.training
        self.eval()
        try:
            for _ in range(max_new_tokens):
                context = input_ids[:, -self.config.context_length:]
                logits, _ = self(context)
                scores = logits[:, -1, :] / temperature
                if top_k and top_k > 0:
                    k = min(int(top_k), scores.size(-1))
                    threshold = torch.topk(scores, k).values[:, [-1]]
                    scores = scores.masked_fill(scores < threshold, -float("inf"))
                if top_p < 1.0:
                    sorted_scores, sorted_indices = torch.sort(scores, descending=True)
                    sorted_probs = torch.softmax(sorted_scores, dim=-1)
                    cumulative = sorted_probs.cumsum(dim=-1)
                    remove = cumulative - sorted_probs >= top_p
                    sorted_scores = sorted_scores.masked_fill(remove, -float("inf"))
                    filtered = torch.full_like(scores, -float("inf"))
                    scores = filtered.scatter(1, sorted_indices, sorted_scores)
                next_id = torch.multinomial(torch.softmax(scores, dim=-1), num_samples=1)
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
