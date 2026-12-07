"""Minimal flash_attn stand-in on torch SDPA, for GPUs without a flash-attn build (RTX 50xx / sm_120).

Covers exactly what UniRig calls: flash_attn_varlen_qkvpacked_func and modules.mha.MHA (cross-attention).
Same maths (softmax(q k^T * scale) v, non-causal), same parameter names, so checkpoints load unchanged.
"""
import torch
import torch.nn.functional as F

__version__ = "2.0.0-sdpa-shim"


def flash_attn_varlen_qkvpacked_func(qkv, cu_seqlens, max_seqlen=None, dropout_p=0.0, softmax_scale=None,
                                     causal=False, **_):
    """qkv: (total, 3, H, D); cu_seqlens: (B+1,) int offsets. Returns (total, H, D)."""
    lens = (cu_seqlens[1:] - cu_seqlens[:-1]).tolist()
    out = torch.empty_like(qkv[:, 0])
    if len(set(lens)) == 1:  # PTv3 pads every patch to the same length: one batched call
        n = lens[0]
        q, k, v = qkv.reshape(-1, n, *qkv.shape[1:]).permute(2, 0, 3, 1, 4).unbind(0)  # (B, H, n, D)
        o = F.scaled_dot_product_attention(q, k, v, dropout_p=dropout_p, is_causal=causal, scale=softmax_scale)
        return o.permute(0, 2, 1, 3).reshape(out.shape)
    for a, b in zip(cu_seqlens[:-1].tolist(), cu_seqlens[1:].tolist()):
        q, k, v = qkv[a:b].permute(1, 2, 0, 3).unbind(0)  # (H, n, D)
        out[a:b] = F.scaled_dot_product_attention(q, k, v, dropout_p=dropout_p, is_causal=causal,
                                                  scale=softmax_scale).transpose(0, 1)
    return out
