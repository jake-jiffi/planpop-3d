"""Vendored CubiCasa5K model architecture for floor plan segmentation.

Only the inference-time model definition is included. Training code,
data loaders, and visualization have been stripped.

Original source: https://github.com/CubiCasa/CubiCasa5k
Modernized fork: https://github.com/EmanuelKuhn/CubiCasa5k
License: See original repository.
"""

from app.services.cubicasa.network import build_model

__all__ = ["build_model"]
