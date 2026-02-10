"""Generate router - accepts wall data and returns 3D mesh files."""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.models.schemas import GenerateRequest, GenerateResponse
from app.services.mesh_generator import generate_mesh, generate_mesh_from_contours

logger = logging.getLogger(__name__)

router = APIRouter()


class ContourGenerateRequest(BaseModel):
    """Request body for contour-based 3D generation."""

    wall_contours: list[dict] = Field(
        description="Wall contours from semantic parsing. Each contour has: "
                    "'points' (list of [x,y] tuples), 'is_outer' (bool), "
                    "'children' (list of child indices for holes)"
    )
    wall_height_mm: float = Field(default=2400.0, description="Wall height in millimetres")
    scale_value: float = Field(
        default=1.0,
        description="Millimetres per coordinate unit. Multiply coordinates by this to get mm.",
    )
    include_ceiling: bool = Field(default=False, description="Whether to include a ceiling mesh")
    include_floor: bool = Field(default=False, description="Whether to include a floor mesh")


@router.post("", response_model=GenerateResponse)
async def generate_3d_model(request: GenerateRequest) -> GenerateResponse:
    """Generate a 3D white-card model from wall segments.

    Takes wall centerline data with scale information and produces
    GLB (binary) and OBJ+MTL (text) output encoded for transport.
    """
    if not request.walls:
        raise HTTPException(status_code=400, detail="At least one wall segment is required.")

    if request.wall_height_mm <= 0:
        raise HTTPException(status_code=400, detail="Wall height must be positive.")

    if request.scale_value <= 0:
        raise HTTPException(status_code=400, detail="Scale value must be positive.")

    try:
        result = generate_mesh(
            walls=request.walls,
            wall_height_mm=request.wall_height_mm,
            wall_thickness_mm=request.wall_thickness_mm,
            scale_value=request.scale_value,
            include_ceiling=request.include_ceiling,
            include_floor=request.include_floor,
        )
        return result
    except Exception as exc:
        logger.error("Failed to generate 3D model: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to generate 3D model.",
        ) from exc


@router.post("/contours", response_model=GenerateResponse)
async def generate_3d_from_contours(request: ContourGenerateRequest) -> GenerateResponse:
    """Generate a 3D white-card model from wall contours (SOLID EXTRUSION).

    This endpoint uses wall contours extracted from the semantic image to
    create solid wall geometry. Each contour defines a wall footprint that
    is extruded vertically to create the 3D wall shape.

    Benefits over centerline-based generation:
    - Exact wall geometry from the semantic image (no thickness guessing)
    - Handles complex wall shapes and intersections naturally
    - Produces solid filled walls, not hollow perimeters

    Args:
        request: ContourGenerateRequest with wall_contours and generation params

    Returns:
        GenerateResponse with GLB and OBJ data
    """
    if not request.wall_contours:
        raise HTTPException(status_code=400, detail="At least one wall contour is required.")

    if request.wall_height_mm <= 0:
        raise HTTPException(status_code=400, detail="Wall height must be positive.")

    if request.scale_value <= 0:
        raise HTTPException(status_code=400, detail="Scale value must be positive.")

    try:
        result = generate_mesh_from_contours(
            contours=request.wall_contours,
            wall_height_mm=request.wall_height_mm,
            scale_value=request.scale_value,
            include_ceiling=request.include_ceiling,
            include_floor=request.include_floor,
        )
        return result
    except Exception as exc:
        logger.error("Failed to generate 3D model from contours: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to generate 3D model from contours.",
        ) from exc
