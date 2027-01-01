"""Small decoder-only Transformer language model; no pretrained weights."""
from dataclasses import asdict, dataclass
import torch
from torch import nn

@dataclass
class ModelConfig:
    vocab_size: int = 257
    block_size: int = 256
    d_model: int = 128
    n_heads: int = 4
    n_layers: int = 4
    dropout: float = 0.1

    def validate(self):
        if self.vocab_size < 2 or self.block_size < 2:
            raise ValueError("vocab_size and block_size must be >= 2")
        if self.d_model < 1 or self.n_heads < 1 or self.n_layers < 1:
            raise ValueError("model dimensions must be positive")
        if self.d_model % self.n_heads:
            raise ValueError("d_model must be divisible by n_heads")
        if not 0.0 <= self.dropout < 1.0:
            raise ValueError("dropout must be in [0, 1)")

class CausalSelfAttention(nn.Module):
    def __init__(self, config: ModelConfig):
        super().__init__()
        self.head_dim = config.d_model // config.n_heads
        self.n_heads = config.n_heads
        self.qkv = nn.Linear(config.d_model, 3 * config.d_model, bias=False)
        self.proj = nn.Linear(config.d_model, config.d_model, bias=False)
        self.attn_dropout = nn.Dropout(config.dropout)
        self.resid_dropout = nn.Dropout(config.dropout)
        mask = torch.tril(torch.ones(config.block_size, config.block_size, dtype=torch.bool))
        self.register_buffer("causal_mask", mask.view(1, 1, config.block_size, config.block_size), persistent=False)

    def forward(self, x):
        batch, steps, width = x.shape
        q, k, v = self.qkv(x).chunk(3, dim=-1)
        def split(t):
            return t.view(batch, steps, self.n_heads, self.head_dim).transpose(1, 2)
        q, k, v = split(q), split(k), split(v)
        scores = (q @ k.transpose(-2, -1)) * (self.head_dim ** -0.5)
        scores = scores.masked_fill(~self.causal_mask[:, :, :steps, :steps], torch.finfo(scores.dtype).min)
        probs = self.attn_dropout(torch.softmax(scores, dim=-1))
        out = (probs @ v).transpose(1, 2).contiguous().view(batch, steps, width)
        return self.resid_dropout(self.proj(out))

class MLP(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(config.d_model, 4 * config.d_model), nn.GELU(),
            nn.Linear(4 * config.d_model, config.d_model), nn.Dropout(config.dropout),
        )
    def forward(self, x):
        return self.net(x)

class TransformerBlock(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.ln1 = nn.LayerNorm(config.d_model)
        self.attn = CausalSelfAttention(config)
        self.ln2 = nn.LayerNorm(config.d_model)
        self.mlp = MLP(config)
    def forward(self, x):
        x = x + self.attn(self.ln1(x))
        return x + self.mlp(self.ln2(x))

class AlphaLanguageModel(nn.Module):
    def __init__(self, config: ModelConfig | None = None):
        super().__init__()
        self.config = config or ModelConfig()
        self.config.validate()
        self.token_embedding = nn.Embedding(self.config.vocab_size, self.config.d_model)
        self.position_embedding = nn.Embedding(self.config.block_size, self.config.d_model)
        self.dropout = nn.Dropout(self.config.dropout)
        self.blocks = nn.Sequential(*[TransformerBlock(self.config) for _ in range(self.config.n_layers)])
        self.final_norm = nn.LayerNorm(self.config.d_model)
        self.lm_head = nn.Linear(self.config.d_model, self.config.vocab_size, bias=False)
        self.lm_head.weight = self.token_embedding.weight
        self.apply(self._init_weights)

    @staticmethod
    def _init_weights(module):
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(self, input_ids, targets=None):
        batch, steps = input_ids.shape
        if steps > self.config.block_size:
            raise ValueError("sequence exceeds configured block_size")
        positions = torch.arange(steps, device=input_ids.device)
        x = self.dropout(self.token_embedding(input_ids) + self.position_embedding(positions)[None, :, :])
        logits = self.lm_head(self.final_norm(self.blocks(x)))
        loss = None
        if targets is not None:
            loss = nn.functional.cross_entropy(logits.reshape(-1, logits.size(-1)), targets.reshape(-1))
        return logits, loss

    @torch.no_grad()
    def generate(
        self,
        input_ids,
        max_new_tokens=80,
        temperature=1.0,
        top_k=None,
        top_p=1.0,
        eos_id=None,
    ):
        """Generate tokens with temperature, top-k/top-p sampling and optional EOS stop."""
        if input_ids.ndim != 2 or input_ids.size(0) < 1 or input_ids.size(1) < 1:
            raise ValueError("input_ids must be a non-empty [batch, sequence] tensor")
        if max_new_tokens < 0:
            raise ValueError("max_new_tokens must be non-negative")
        if temperature <= 0:
            raise ValueError("temperature must be greater than zero")
        if top_k is not None and top_k < 1:
            raise ValueError("top_k must be a positive integer or None")
        if not 0.0 < top_p <= 1.0:
            raise ValueError("top_p must be in the interval (0, 1]")
        if eos_id is not None and not 0 <= int(eos_id) < self.config.vocab_size:
            raise ValueError("eos_id is outside the configured vocabulary")

        self.eval()
        finished = torch.zeros(input_ids.size(0), dtype=torch.bool, device=input_ids.device)
        for _ in range(max_new_tokens):
            context = input_ids[:, -self.config.block_size:]
            logits, _ = self(context)
            next_logits = logits[:, -1, :] / float(temperature)

            if top_k is not None:
                k = min(int(top_k), next_logits.size(-1))
                threshold = torch.topk(next_logits, k, dim=-1).values[:, -1, None]
                next_logits = next_logits.masked_fill(next_logits < threshold, float("-inf"))

            if top_p < 1.0:
                sorted_logits, sorted_indices = torch.sort(next_logits, descending=True, dim=-1)
                sorted_probs = torch.softmax(sorted_logits, dim=-1)
                cumulative_probs = torch.cumsum(sorted_probs, dim=-1)
                remove_sorted = cumulative_probs > top_p
                remove_sorted[..., 1:] = remove_sorted[..., :-1].clone()
                remove_sorted[..., 0] = False
                remove_indices = torch.zeros_like(remove_sorted).scatter(
                    -1, sorted_indices, remove_sorted
                )
                next_logits = next_logits.masked_fill(remove_indices, float("-inf"))

            probabilities = torch.softmax(next_logits, dim=-1)
            next_id = torch.multinomial(probabilities, num_samples=1)
            if eos_id is not None:
                eos_tensor = torch.full_like(next_id, int(eos_id))
                next_id = torch.where(finished[:, None], eos_tensor, next_id)
                finished = finished | next_id.squeeze(-1).eq(int(eos_id))
            input_ids = torch.cat((input_ids, next_id), dim=1)
            if eos_id is not None and bool(finished.all()):
                break
        return input_ids

    def parameter_count(self):
        return sum(p.numel() for p in self.parameters() if p.requires_grad)
