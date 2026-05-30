"""
Pydantic models for request/response
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


# === Knowledge Base ===
class ScrapeRequest(BaseModel):
    url: str = Field(..., description="Product page URL to scrape")


class ScrapeResponse(BaseModel):
    success: bool
    message: str
    title: str = ""
    source: str = ""


class TextAddRequest(BaseModel):
    title: str = Field(..., description="Title for this content")
    content: str = Field(..., description="Text content to add")
    source: str = Field(default="manual", description="Source identifier")


class TextAddResponse(BaseModel):
    success: bool
    message: str
    chunks_added: int = 0


class FileUploadResponse(BaseModel):
    success: bool
    message: str
    filename: str = ""
    chunks_added: int = 0


class KnowledgeItem(BaseModel):
    id: str
    title: str
    source: str
    content_preview: str
    created_at: str


class KnowledgeListResponse(BaseModel):
    total: int
    items: list[KnowledgeItem]


class DeleteRequest(BaseModel):
    id: str


class SearchRequest(BaseModel):
    query: str = Field(..., description="Search query")
    limit: int = Field(default=10, description="Max results")


class SearchResultItem(BaseModel):
    id: str
    title: str
    content: str
    source: str
    distance: float


class SearchResponse(BaseModel):
    query: str
    total: int
    items: list[SearchResultItem]


# === Chat ===
class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    question: str
    history: list[ChatMessage] = []


class ChatResponse(BaseModel):
    answer: str
    sources: list[str] = []


# === Recommendation ===
class RecommendRequest(BaseModel):
    # Customer profile
    identity: str = Field(default="学生", description="学生/职场/设计师/程序员/普通用户")
    gender: str = Field(default="不限", description="男/女/不限")
    major: str = Field(default="", description="专业，如计算机、设计、会计")
    scenario: str = Field(default="办公", description="使用场景：办公/游戏/编程/绘画/影音/综合")
    budget_min: int = Field(default=0, description="预算下限（元）")
    budget_max: int = Field(default=15000, description="预算上限（元）")
    battery_priority: str = Field(default="中等", description="续航偏好：不在意/中等/很重要")
    screen_size: str = Field(default="14寸", description="屏幕偏好：13寸/14寸/15寸/16寸")
    weight_preference: str = Field(default="中等", description="重量偏好：越轻越好/中等/无所谓")
    special_needs: str = Field(default="", description="特殊需求，如触控屏、指纹识别等")


class RecommendResponse(BaseModel):
    recommendations: str  # Markdown formatted recommendations


# === Config Check ===
class ConfigCheckResponse(BaseModel):
    configured: bool
    llm_api_url: str
    llm_model: str
    has_api_key: bool


# === Feedback ===
class FeedbackRequest(BaseModel):
    message_id: str
    rating: str  # "up" or "down"
    message_snippet: str = ""


class FeedbackResponse(BaseModel):
    success: bool
    message: str


# === Chat History ===
class ChatHistorySaveRequest(BaseModel):
    history: list[dict]
