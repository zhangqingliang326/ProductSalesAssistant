"""
API routes - Configuration management
"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import httpx
import json
from pathlib import Path
from config import settings


router = APIRouter(prefix="/api/config", tags=["config"])


class ConfigTestRequest(BaseModel):
    llm_api_url: str
    llm_api_key: str
    llm_model: str


class ConfigSaveRequest(BaseModel):
    llm_api_url: str
    llm_api_key: str
    llm_model: str


class ConfigTestResponse(BaseModel):
    success: bool
    message: str


@router.get("/")
async def get_config():
    """Get current API configuration (key is masked)"""
    masked_key = ""
    if settings.llm_api_key:
        masked_key = settings.llm_api_key[:8] + "****" + settings.llm_api_key[-4:]
    return {
        "llm_api_url": settings.llm_api_url,
        "llm_api_key": masked_key,
        "llm_api_key_full": settings.llm_api_key,
        "llm_model": settings.llm_model,
        "has_api_key": bool(settings.llm_api_key),
    }


@router.post("/test")
async def test_config(req: ConfigTestRequest):
    """Test the API connection with provided credentials"""
    if not req.llm_api_key or not req.llm_api_url:
        return ConfigTestResponse(
            success=False,
            message="请填写 API 地址和 API Key",
        )

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {req.llm_api_key}",
    }
    payload = {
        "model": req.llm_model,
        "messages": [{"role": "user", "content": "你好，测试连接是否正常，请简短回复"}],
        "max_tokens": 20,
    }
    url = f"{req.llm_api_url.rstrip('/')}/chat/completions"

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                reply = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                return ConfigTestResponse(
                    success=True,
                    message=f"连接成功！模型回复：{reply[:50]}",
                )
            elif resp.status_code == 401:
                error_msg = resp.text[:200]
                return ConfigTestResponse(
                    success=False,
                    message=f"认证失败 (401)：API Key 无效或被拒绝。请检查 Key 是否正确。返回信息：{error_msg}",
                )
            else:
                return ConfigTestResponse(
                    success=False,
                    message=f"HTTP {resp.status_code}：{resp.text[:200]}",
                )
    except httpx.ConnectError:
        return ConfigTestResponse(
            success=False,
            message="连接失败：无法连接到该地址，请检查 URL 是否正确",
        )
    except httpx.TimeoutException:
        return ConfigTestResponse(
            success=False,
            message="连接超时：服务端 30 秒内未响应",
        )
    except Exception as e:
        return ConfigTestResponse(
            success=False,
            message=f"异常：{str(e)[:200]}",
        )


@router.post("/save")
async def save_config(req: ConfigSaveRequest):
    """Save config to user_config.json"""
    config_file = settings.data_dir / "user_config.json"
    try:
        data = {
            "llm_api_url": req.llm_api_url,
            "llm_api_key": req.llm_api_key,
            "llm_model": req.llm_model,
        }
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return JSONResponse({
            "success": True,
            "message": f"配置已保存到 {config_file}，重启服务后生效。",
            "file": str(config_file),
        })
    except Exception as e:
        return JSONResponse({
            "success": False,
            "message": f"保存失败：{str(e)}",
        })
