"""flash_attn.modules.mha.MHA subset (self- or cross-attention, batch-first) on torch SDPA."""
import torch.nn as nn
import torch.nn.functional as F


class MHA(nn.Module):
    def __init__(self, embed_dim, num_heads, cross_attn=False, qkv_proj_bias=True, out_proj_bias=True,
                 dropout=0.0, softmax_scale=None, causal=False, **_):
        super().__init__()
        self.embed_dim, self.num_heads, self.head_dim = embed_dim, num_heads, embed_dim // num_heads
        self.cross_attn, self.dropout, self.softmax_scale, self.causal = cross_attn, dropout, softmax_scale, causal
        if cross_attn:
            self.Wq = nn.Linear(embed_dim, embed_dim, bias=qkv_proj_bias)
            self.Wkv = nn.Linear(embed_dim, 2 * embed_dim, bias=qkv_proj_bias)
        else:
            self.Wqkv = nn.Linear(embed_dim, 3 * embed_dim, bias=qkv_proj_bias)
        self.out_proj = nn.Linear(embed_dim, embed_dim, bias=out_proj_bias)

    def forward(self, x, x_kv=None, **_):
        B, S, _e = x.shape
        H, D = self.num_heads, self.head_dim
        if self.cross_attn:
            kv_in = x if x_kv is None else x_kv
            q = self.Wq(x).view(B, S, H, D)
            k, v = self.Wkv(kv_in).view(B, kv_in.shape[1], 2, H, D).unbind(2)
        else:
            q, k, v = self.Wqkv(x).view(B, S, 3, H, D).unbind(2)
        o = F.scaled_dot_product_attention(q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2),
                                           dropout_p=self.dropout if self.training else 0.0,
                                           is_causal=self.causal, scale=self.softmax_scale)
        return self.out_proj(o.transpose(1, 2).reshape(B, S, H * D))
