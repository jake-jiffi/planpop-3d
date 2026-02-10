"""CubiCasa5K hourglass network for floor plan semantic segmentation.

Vendored from https://github.com/EmanuelKuhn/CubiCasa5k with modifications:
- Removed init_weights() (only needed for training)
- Removed dependency on model_1427.py
- Added build_model() factory for inference use

The model outputs 44 channels:
  - Channels 0-20 (21): heatmaps (sigmoid-activated)
  - Channels 21-32 (12): room segmentation logits
  - Channels 33-43 (11): icon segmentation logits

Room classes (index within room slice):
  0: Background, 1: Outdoor, 2: Wall, 3: Kitchen,
  4: Living Room, 5: Bedroom, 6: Bath, 7: Hallway,
  8: Railing, 9: Storage, 10: Garage, 11: Other rooms
"""

from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F


# Number of output channels for the pretrained model
N_CLASSES = 44

# Channel split: [heatmaps, room_classes, icon_classes]
SPLIT = [21, 12, 11]

# Room class indices (within the room segmentation slice)
ROOM_CLASSES = [
    "Background", "Outdoor", "Wall", "Kitchen", "Living Room",
    "Bedroom", "Bath", "Hallway", "Railing", "Storage",
    "Garage", "Other rooms",
]

WALL_CLASS_INDEX = 2  # "Wall" in room segmentation


class _Residual(nn.Module):
    """Residual block used in the hourglass network."""

    def __init__(self, num_in: int, num_out: int) -> None:
        super().__init__()
        self.num_in = num_in
        self.num_out = num_out
        self.bn = nn.BatchNorm2d(num_in)
        self.relu = nn.ReLU(inplace=True)
        self.conv1 = nn.Conv2d(num_in, num_out // 2, bias=True, kernel_size=1)
        self.bn1 = nn.BatchNorm2d(num_out // 2)
        self.conv2 = nn.Conv2d(
            num_out // 2, num_out // 2, bias=True, kernel_size=3, stride=1, padding=1
        )
        self.bn2 = nn.BatchNorm2d(num_out // 2)
        self.conv3 = nn.Conv2d(num_out // 2, num_out, bias=True, kernel_size=1)

        if num_in != num_out:
            self.conv4 = nn.Conv2d(num_in, num_out, bias=True, kernel_size=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        residual = x
        out = self.bn(x)
        out = self.relu(out)
        out = self.conv1(out)
        out = self.bn1(out)
        out = self.relu(out)
        out = self.conv2(out)
        out = self.bn2(out)
        out = self.relu(out)
        out = self.conv3(out)

        if self.num_in != self.num_out:
            residual = self.conv4(x)

        return out + residual


class _HourglassNetwork(nn.Module):
    """Multi-task hourglass network from CubiCasa5K.

    Architecture: encoder-decoder with skip connections at each scale.
    Input: [B, 3, H, W] RGB image (arbitrary resolution).
    Output: [B, n_classes, H, W] prediction tensor.
    """

    def __init__(self, n_classes: int) -> None:
        super().__init__()
        # Stem
        self.conv1_ = nn.Conv2d(3, 64, bias=True, kernel_size=7, stride=2, padding=3)
        self.bn1 = nn.BatchNorm2d(64)
        self.relu1 = nn.ReLU(inplace=True)
        self.r01 = _Residual(64, 128)
        self.maxpool = nn.MaxPool2d(kernel_size=2, stride=2)
        self.r02 = _Residual(128, 128)
        self.r03 = _Residual(128, 128)
        self.r04 = _Residual(128, 256)

        # Encoder path (a)
        self.maxpool1 = nn.MaxPool2d(kernel_size=2, stride=2)
        self.r11_a = _Residual(256, 256)
        self.r12_a = _Residual(256, 256)
        self.r13_a = _Residual(256, 256)

        self.maxpool2 = nn.MaxPool2d(kernel_size=2, stride=2)
        self.r21_a = _Residual(256, 256)
        self.r22_a = _Residual(256, 256)
        self.r23_a = _Residual(256, 256)

        self.maxpool3 = nn.MaxPool2d(kernel_size=2, stride=2)
        self.r31_a = _Residual(256, 256)
        self.r32_a = _Residual(256, 256)
        self.r33_a = _Residual(256, 256)

        self.maxpool4 = nn.MaxPool2d(kernel_size=2, stride=2)
        self.r41_a = _Residual(256, 256)
        self.r42_a = _Residual(256, 256)
        self.r43_a = _Residual(256, 256)
        self.r44_a = _Residual(256, 512)
        self.r45_a = _Residual(512, 512)
        self.upsample4 = nn.ConvTranspose2d(512, 512, kernel_size=2, stride=2)

        # Skip path (b)
        self.r41_b = _Residual(256, 256)
        self.r42_b = _Residual(256, 256)
        self.r43_b = _Residual(256, 512)

        self.r4_ = _Residual(512, 512)
        self.upsample3 = nn.ConvTranspose2d(512, 512, kernel_size=2, stride=2)

        self.r31_b = _Residual(256, 256)
        self.r32_b = _Residual(256, 256)
        self.r33_b = _Residual(256, 512)

        self.r3_ = _Residual(512, 512)
        self.upsample2 = nn.ConvTranspose2d(512, 512, kernel_size=2, stride=2)

        self.r21_b = _Residual(256, 256)
        self.r22_b = _Residual(256, 256)
        self.r23_b = _Residual(256, 512)

        self.r2_ = _Residual(512, 512)
        self.upsample1 = nn.ConvTranspose2d(512, 512, kernel_size=2, stride=2)

        self.r11_b = _Residual(256, 256)
        self.r12_b = _Residual(256, 256)
        self.r13_b = _Residual(256, 512)

        # Head
        self.conv2_ = nn.Conv2d(512, 512, bias=True, kernel_size=1)
        self.bn2 = nn.BatchNorm2d(512)
        self.relu2 = nn.ReLU(inplace=True)
        self.conv3_ = nn.Conv2d(512, 256, bias=True, kernel_size=1)
        self.bn3 = nn.BatchNorm2d(256)
        self.relu3 = nn.ReLU(inplace=True)
        self.conv4_ = nn.Conv2d(256, n_classes, bias=True, kernel_size=1)
        self.upsample = nn.ConvTranspose2d(
            n_classes, n_classes, kernel_size=4, stride=4
        )
        self.sigmoid = nn.Sigmoid()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # Stem
        out = self.conv1_(x)
        out = self.bn1(out)
        out = self.relu1(out)
        out = self.maxpool(out)
        out = self.r01(out)
        out = self.r02(out)
        out = self.r03(out)
        out = self.r04(out)

        # Scale 1
        out1a = self.maxpool1(out)
        out1a = self.r11_a(out1a)
        out1a = self.r12_a(out1a)
        out1a = self.r13_a(out1a)

        out1b = self.r11_b(out)
        out1b = self.r12_b(out1b)
        out1b = self.r13_b(out1b)

        # Scale 2
        out2a = self.maxpool2(out1a)
        out2a = self.r21_a(out2a)
        out2a = self.r22_a(out2a)
        out2a = self.r23_a(out2a)

        out2b = self.r21_b(out1a)
        out2b = self.r22_b(out2b)
        out2b = self.r23_b(out2b)

        # Scale 3
        out3a = self.maxpool3(out2a)
        out3a = self.r31_a(out3a)
        out3a = self.r32_a(out3a)
        out3a = self.r33_a(out3a)

        out3b = self.r31_b(out2a)
        out3b = self.r32_b(out3b)
        out3b = self.r33_b(out3b)

        # Scale 4 (bottleneck)
        out4a = self.maxpool4(out3a)
        out4a = self.r41_a(out4a)
        out4a = self.r42_a(out4a)
        out4a = self.r43_a(out4a)
        out4a = self.r44_a(out4a)
        out4a = self.r45_a(out4a)

        out4b = self.r41_b(out3a)
        out4b = self.r42_b(out4b)
        out4b = self.r43_b(out4b)

        # Decoder
        out4_ = self.upsample4(out4a)
        out4 = self._upsample_add(out4_, out4b)
        out4 = self.r4_(out4)

        out3_ = self.upsample3(out4)
        out3 = self._upsample_add(out3_, out3b)
        out3 = self.r3_(out3)

        out2_ = self.upsample2(out3)
        out2 = self._upsample_add(out2_, out2b)
        out2 = self.r2_(out2)

        out1_ = self.upsample1(out2)
        out = self._upsample_add(out1_, out1b)

        # Head
        out = self.conv2_(out)
        out = self.bn2(out)
        out = self.relu2(out)
        out = self.conv3_(out)
        out = self.bn3(out)
        out = self.relu3(out)
        out = self.conv4_(out)
        out = self.upsample(out)

        # First 21 channels are heatmaps → sigmoid
        out[:, :21] = self.sigmoid(out[:, :21])
        return out

    def _upsample_add(self, x: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
        """Upsample x to match y's spatial dims, then add."""
        _, _, h, w = y.size()
        if y.shape != x.shape:
            return (
                F.interpolate(x, size=(h, w), mode="bilinear", align_corners=False) + y
            )
        return x + y


def build_model() -> _HourglassNetwork:
    """Build CubiCasa5K model configured for 44-class output.

    The model is initially created with 51 output classes (matching the
    original architecture), then the final conv and upsample layers are
    replaced with 44-class versions to match the pretrained checkpoint.
    """
    model = _HourglassNetwork(n_classes=51)

    # Override output layers to match the pretrained checkpoint (44 classes)
    model.conv4_ = nn.Conv2d(256, N_CLASSES, bias=True, kernel_size=1)
    model.upsample = nn.ConvTranspose2d(
        N_CLASSES, N_CLASSES, kernel_size=4, stride=4
    )

    return model
