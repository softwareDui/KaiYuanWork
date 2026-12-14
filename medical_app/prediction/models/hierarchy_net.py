"""Shared residual adapter on frozen domain BGE embeddings."""
import torch
from torch import nn


class HierarchicalAdapter(nn.Module):
    # 分层实验先估计粗粒度证候组，再利用组分布修正细分类得分。
    def __init__(self, dim, groups, labels):
        super().__init__()
        self.shared = nn.Sequential(nn.LayerNorm(dim),nn.Linear(dim,384),nn.GELU(),nn.Dropout(.25))
        self.coarse = nn.Linear(384,groups)
        self.fine = nn.Linear(384+groups,labels)

    def forward(self, pooled, original):
        hidden = self.shared(pooled)
        group = self.coarse(hidden)
        # 将修正量加在原始得分上，保留编码器已有的分类信息。
        fine = original + self.fine(torch.cat([hidden,group.softmax(-1)],-1))
        return group,fine


class SyndromeTransformer(nn.Module):
    """One BGE backbone with a group-conditioned residual classification head."""
    def __init__(self, config, groups, strength):
        super().__init__()
        from transformers import BertModel
        self.encoder = BertModel(config)
        self.linear = nn.Linear(config.hidden_size,config.num_labels)
        self.adapter = HierarchicalAdapter(config.hidden_size,groups,config.num_labels)
        self.strength = strength

    def forward(self, **inputs):
        pooled = self.encoder(**inputs).pooler_output
        base = self.linear(pooled)
        groups,fine = self.adapter(pooled,base)
        # 先按强度混合两套原始得分，再归一化得到细分类分布。
        return groups.softmax(-1),base.lerp(fine,self.strength).softmax(-1)
