"""User-friendly error messages mapper"""
from typing import Dict, Optional


class ErrorMessage:
    """Error message with user-friendly text and action"""

    def __init__(
        self,
        user_friendly: str,
        action: Optional[str] = None,
        guide_url: Optional[str] = None,
        severity: str = "medium"
    ):
        self.user_friendly = user_friendly
        self.action = action
        self.guide_url = guide_url
        self.severity = severity

    def to_dict(self) -> Dict:
        return {
            "message": self.user_friendly,
            "action": self.action,
            "guide_url": self.guide_url,
            "severity": self.severity
        }


# Error message templates
ERROR_MESSAGES = {
    # Bot detection errors
    "bot_detected": ErrorMessage(
        user_friendly="YouTube 检测到机器人访问，视频下载被拦截",
        action="请访问管理页面 (/admin) 更新 YouTube cookies",
        guide_url="/admin",
        severity="high"
    ),

    "sign_in_required": ErrorMessage(
        user_friendly="需要登录验证 - YouTube cookies 可能已过期",
        action="请更新 YouTube cookies 文件",
        guide_url="/admin",
        severity="high"
    ),

    # Transcript errors
    "no_transcripts": ErrorMessage(
        user_friendly="该视频没有可用的字幕",
        action="系统将使用 Whisper 自动转录（需要更长时间，并需要有效的 cookies）",
        severity="info"
    ),

    "transcripts_disabled": ErrorMessage(
        user_friendly="视频作者已禁用字幕功能",
        action="系统将尝试使用 Whisper 转录，请确保 cookies 有效",
        severity="medium"
    ),

    # Network errors
    "network_error": ErrorMessage(
        user_friendly="网络连接失败",
        action="请检查网络连接后重试",
        severity="medium"
    ),

    "timeout": ErrorMessage(
        user_friendly="操作超时 - 视频可能过大或网络较慢",
        action="请稍后重试，或联系管理员",
        severity="medium"
    ),

    # API errors
    "quota_exceeded": ErrorMessage(
        user_friendly="YouTube API 配额已用完",
        action="请明天再试或联系管理员增加配额",
        severity="high"
    ),

    "api_key_invalid": ErrorMessage(
        user_friendly="YouTube API 密钥无效",
        action="请联系管理员检查 API 配置",
        severity="critical"
    ),

    # Video errors
    "video_unavailable": ErrorMessage(
        user_friendly="视频不可访问（可能已删除或设为私密）",
        action="请检查视频 URL 是否正确",
        severity="low"
    ),

    "age_restricted": ErrorMessage(
        user_friendly="年龄限制视频 - 需要登录验证",
        action="请确保使用的 cookies 来自已登录账号",
        guide_url="/admin",
        severity="medium"
    ),

    # OpenAI errors
    "openai_quota": ErrorMessage(
        user_friendly="OpenAI API 配额不足",
        action="请联系管理员充值或检查配额",
        severity="critical"
    ),

    "openai_key_invalid": ErrorMessage(
        user_friendly="OpenAI API 密钥无效",
        action="请联系管理员检查 API 配置",
        severity="critical"
    ),

    # Database errors
    "database_error": ErrorMessage(
        user_friendly="数据库错误",
        action="请稍后重试，如问题持续请联系管理员",
        severity="high"
    ),

    # Generic errors
    "unknown_error": ErrorMessage(
        user_friendly="未知错误",
        action="请联系管理员并提供视频 URL",
        severity="medium"
    ),
}


def get_friendly_error(error_text: str) -> ErrorMessage:
    """
    Convert technical error message to user-friendly message

    Args:
        error_text: Technical error message

    Returns:
        ErrorMessage object with user-friendly text
    """
    error_lower = error_text.lower()

    # Check for bot detection
    if "bot" in error_lower or "sign in" in error_lower:
        if "cookies" in error_lower:
            return ERROR_MESSAGES["sign_in_required"]
        return ERROR_MESSAGES["bot_detected"]

    # Check for transcript errors
    if "transcript" in error_lower or "subtitle" in error_lower:
        if "disabled" in error_lower:
            return ERROR_MESSAGES["transcripts_disabled"]
        return ERROR_MESSAGES["no_transcripts"]

    # Check for network errors
    if "network" in error_lower or "connection" in error_lower:
        return ERROR_MESSAGES["network_error"]

    if "timeout" in error_lower or "timed out" in error_lower:
        return ERROR_MESSAGES["timeout"]

    # Check for API errors
    if "quota" in error_lower:
        if "youtube" in error_lower:
            return ERROR_MESSAGES["quota_exceeded"]
        if "openai" in error_lower:
            return ERROR_MESSAGES["openai_quota"]

    if "api key" in error_lower or "api_key" in error_lower:
        if "youtube" in error_lower:
            return ERROR_MESSAGES["api_key_invalid"]
        if "openai" in error_lower:
            return ERROR_MESSAGES["openai_key_invalid"]

    # Check for video errors
    if "unavailable" in error_lower or "not available" in error_lower:
        return ERROR_MESSAGES["video_unavailable"]

    if "age" in error_lower and "restrict" in error_lower:
        return ERROR_MESSAGES["age_restricted"]

    # Check for database errors
    if "database" in error_lower or "psycopg" in error_lower or "sqlalchemy" in error_lower:
        return ERROR_MESSAGES["database_error"]

    # Default to unknown error
    return ERROR_MESSAGES["unknown_error"]


def format_error_for_user(error_text: str, include_technical: bool = False) -> Dict:
    """
    Format error message for user display

    Args:
        error_text: Technical error message
        include_technical: Whether to include technical details

    Returns:
        Dictionary with user-friendly error information
    """
    friendly_error = get_friendly_error(error_text)
    result = friendly_error.to_dict()

    if include_technical:
        result["technical_details"] = error_text

    return result
