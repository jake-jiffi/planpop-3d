"""PlanPop 3D Processor - FastAPI microservice for floor plan parsing and 3D generation."""

from dotenv import load_dotenv
load_dotenv()  # Load environment variables from .env file

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import health, parse, generate, semantic

app = FastAPI(
    title="PlanPop 3D Processor",
    description="Converts 2D floor plans into 3D white-card models",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, tags=["health"])
app.include_router(parse.router, prefix="/parse", tags=["parse"])
app.include_router(generate.router, prefix="/generate", tags=["generate"])
app.include_router(semantic.router, prefix="/parse", tags=["semantic"])
