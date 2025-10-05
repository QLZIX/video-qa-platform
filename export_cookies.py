#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动从浏览器导出YouTube cookies
使用yt-dlp的--cookies-from-browser功能

用法:
    python export_cookies.py [浏览器名称]

支持的浏览器: chrome, edge, firefox, brave, opera, vivaldi

示例:
    python export_cookies.py chrome
    python export_cookies.py edge
"""

import sys
import io
import subprocess
from pathlib import Path

# 修复Windows控制台编码问题
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# 项目根目录
PROJECT_ROOT = Path(__file__).parent
COOKIES_FILE = PROJECT_ROOT / "backend" / "cookies" / "youtube.txt"

# 支持的浏览器
SUPPORTED_BROWSERS = ["chrome", "edge", "firefox", "brave", "opera", "vivaldi", "chromium"]

def export_cookies(browser: str = "chrome"):
    """从浏览器导出cookies到文件"""

    if browser.lower() not in SUPPORTED_BROWSERS:
        print(f"❌ 不支持的浏览器: {browser}")
        print(f"✅ 支持的浏览器: {', '.join(SUPPORTED_BROWSERS)}")
        return False

    # 确保cookies目录存在
    COOKIES_FILE.parent.mkdir(parents=True, exist_ok=True)

    print(f"📦 从 {browser.upper()} 导出YouTube cookies...")
    print(f"📁 目标文件: {COOKIES_FILE}")

    # 使用yt-dlp导出cookies
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--cookies-from-browser", browser,
        "--cookies", str(COOKIES_FILE),
        "--skip-download",
        "--no-warnings",
        "https://www.youtube.com/watch?v=jNQXAC9IVRw"  # 任意YouTube视频
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )

        if result.returncode == 0 and COOKIES_FILE.exists():
            # 统计cookies数量
            with open(COOKIES_FILE, 'r') as f:
                lines = [line.strip() for line in f if line.strip() and not line.startswith('#')]
                cookie_count = len(lines)

            print(f"✅ 成功导出 {cookie_count} 个cookies")
            print(f"📄 文件大小: {COOKIES_FILE.stat().st_size} bytes")

            # 检查关键cookies
            with open(COOKIES_FILE, 'r') as f:
                content = f.read()
                required_cookies = ['SID', 'HSID', 'SSID', 'LOGIN_INFO', '__Secure-1PSID']
                missing = [c for c in required_cookies if c not in content]

                if missing:
                    print(f"⚠️  缺少关键cookies: {', '.join(missing)}")
                    print("💡 请确保:")
                    print("   1. 浏览器已登录YouTube")
                    print("   2. 访问过YouTube视频页面")
                    print("   3. 允许yt-dlp访问浏览器数据")
                else:
                    print("✅ 所有关键cookies都已导出")

            print("\n🔄 下一步:")
            print("   docker-compose restart api celery_worker")
            return True
        else:
            print(f"❌ 导出失败")
            if result.stderr:
                print(f"错误: {result.stderr}")
            return False

    except subprocess.TimeoutExpired:
        print("❌ 导出超时（30秒）")
        return False
    except FileNotFoundError:
        print("❌ 未找到yt-dlp，请先安装:")
        print("   pip install yt-dlp")
        return False
    except Exception as e:
        print(f"❌ 导出失败: {e}")
        return False


def main():
    """主函数"""

    # 检查yt-dlp是否安装
    try:
        result = subprocess.run(
            [sys.executable, "-m", "yt_dlp", "--version"],
            capture_output=True,
            text=True
        )
        print(f"ℹ️  yt-dlp版本: {result.stdout.strip()}")
    except Exception as e:
        print("❌ 未安装yt-dlp，请先安装:")
        print("   pip install yt-dlp")
        print(f"   错误: {e}")
        sys.exit(1)

    # 获取浏览器参数
    browser = sys.argv[1] if len(sys.argv) > 1 else "chrome"

    print(f"\n{'='*60}")
    print(f"  YouTube Cookies 自动导出工具")
    print(f"{'='*60}\n")

    # 导出cookies
    success = export_cookies(browser)

    print(f"\n{'='*60}\n")

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
