"""
API routes - Product Recommendation
"""
from fastapi import APIRouter, HTTPException
from models import RecommendRequest, RecommendResponse, ConfigCheckResponse
from ai.recommender import recommend_products
from config import settings


router = APIRouter(prefix="/api/recommend", tags=["recommend"])


@router.post("/products", response_model=RecommendResponse)
async def recommend(req: RecommendRequest):
    """Get product recommendations based on customer profile"""
    profile = req.model_dump()
    recommendation = await recommend_products(profile)
    return RecommendResponse(recommendations=recommendation)


@router.get("/config-check", response_model=ConfigCheckResponse)
async def check_config():
    """Check if LLM is configured"""
    return ConfigCheckResponse(
        configured=bool(settings.llm_api_key and settings.llm_api_url),
        llm_api_url=settings.llm_api_url,
        llm_model=settings.llm_model,
        has_api_key=bool(settings.llm_api_key),
    )
