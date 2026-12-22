"""Optional learned RGB correction. The physical transform is in data/phase1.py."""
import torch
from torch import nn


class ColorAdapter(nn.Module):
    def __init__(self):
        super().__init__()
        self.adapt = nn.Conv2d(3,3,1)
        nn.init.zeros_(self.adapt.weight)
        nn.init.zeros_(self.adapt.bias)
        self.register_buffer('mean', torch.tensor([.485,.456,.406]).view(1,3,1,1))
        self.register_buffer('std', torch.tensor([.229,.224,.225]).view(1,3,1,1))

    def forward(self, normalized):
        # Compute the residual in display RGB units, preserve exact initial identity.
        rgb = normalized * self.std + self.mean
        return normalized + self.adapt(rgb) / self.std
