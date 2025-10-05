"""Admin API endpoints for system management"""
import logging
from fastapi import APIRouter, HTTPException, UploadFile, File, Depends
from fastapi.responses import JSONResponse
from pathlib import Path
from datetime import datetime
from typing import Optional
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["admin"])

# Cookies directory
COOKIES_DIR = Path("/app/cookies")
COOKIES_DIR.mkdir(exist_ok=True)


class CookiesInfo(BaseModel):
    """Cookies file information"""
    exists: bool
    last_modified: Optional[str] = None
    file_size: Optional[int] = None
    age_hours: Optional[float] = None


# Simple authentication (replace with proper auth in production)
def verify_admin_token(token: str = None) -> bool:
    """
    Verify admin token

    In production, replace this with proper authentication:
    - Use OAuth2 with password flow
    - Use JWT tokens
    - Use session-based auth
    """
    # TODO: Implement proper authentication
    # For now, this is a placeholder that accepts any token
    return True


@router.get("/cookies/status", response_model=CookiesInfo)
async def get_cookies_status():
    """
    Get current cookies file status

    Returns information about the YouTube cookies file:
    - Whether it exists
    - Last modification time
    - File size
    - Age in hours
    """
    cookies_file = COOKIES_DIR / "youtube.txt"

    if not cookies_file.exists():
        return CookiesInfo(exists=False)

    stat = cookies_file.stat()
    modified_time = datetime.fromtimestamp(stat.st_mtime)
    age_hours = (datetime.now() - modified_time).total_seconds() / 3600

    return CookiesInfo(
        exists=True,
        last_modified=modified_time.isoformat(),
        file_size=stat.st_size,
        age_hours=round(age_hours, 2)
    )


@router.post("/cookies/upload")
async def upload_cookies(
    file: UploadFile = File(...),
    admin_token: str = None
):
    """
    Upload new YouTube cookies file

    This endpoint allows administrators to update the YouTube cookies file
    without SSH access to the server.

    Steps to use:
    1. Export cookies using "Get cookies.txt LOCALLY" browser extension
    2. Upload the exported file through this API
    3. The system will automatically use the new cookies

    Args:
        file: Cookies file in Netscape format (.txt)
        admin_token: Admin authentication token (optional for now)

    Returns:
        Success message with file info
    """
    # Verify authentication
    if not verify_admin_token(admin_token):
        raise HTTPException(status_code=401, detail="Unauthorized")

    # Validate file
    if not file.filename.endswith('.txt'):
        raise HTTPException(
            status_code=400,
            detail="Invalid file format. Please upload a .txt file"
        )

    try:
        # Read file content
        content = await file.read()

        # Validate it's a valid Netscape cookies file
        content_str = content.decode('utf-8')
        if "# Netscape HTTP Cookie File" not in content_str:
            raise HTTPException(
                status_code=400,
                detail="Invalid cookies file format. Please use Netscape format"
            )

        # Backup existing cookies file
        cookies_file = COOKIES_DIR / "youtube.txt"
        if cookies_file.exists():
            backup_file = COOKIES_DIR / f"youtube.txt.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            cookies_file.rename(backup_file)
            logger.info(f"Backed up existing cookies to {backup_file}")

        # Save new cookies file
        cookies_file.write_bytes(content)
        logger.info(f"Uploaded new cookies file: {len(content)} bytes")

        return {
            "status": "success",
            "message": "Cookies file uploaded successfully",
            "file_size": len(content),
            "uploaded_at": datetime.now().isoformat()
        }

    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Invalid file encoding. File must be UTF-8 text"
        )
    except Exception as e:
        logger.error(f"Failed to upload cookies: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to upload cookies: {str(e)}"
        )


@router.delete("/cookies")
async def delete_cookies(admin_token: str = None):
    """
    Delete current cookies file

    This can be used to force the system to work without cookies
    (may result in bot detection issues)

    Args:
        admin_token: Admin authentication token

    Returns:
        Success message
    """
    # Verify authentication
    if not verify_admin_token(admin_token):
        raise HTTPException(status_code=401, detail="Unauthorized")

    cookies_file = COOKIES_DIR / "youtube.txt"

    if not cookies_file.exists():
        raise HTTPException(status_code=404, detail="Cookies file not found")

    try:
        # Backup before deleting
        backup_file = COOKIES_DIR / f"youtube.txt.deleted.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        cookies_file.rename(backup_file)
        logger.info(f"Deleted cookies file (backed up to {backup_file})")

        return {
            "status": "success",
            "message": "Cookies file deleted",
            "backup_file": backup_file.name
        }

    except Exception as e:
        logger.error(f"Failed to delete cookies: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to delete cookies: {str(e)}"
        )


@router.get("/health")
async def admin_health():
    """Health check for admin API"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat()
    }
