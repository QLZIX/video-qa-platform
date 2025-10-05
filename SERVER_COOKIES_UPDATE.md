# 服务器端 Cookies 更新指南

## 🎯 概述

部署到生产环境后，管理员可以通过以下方式更新 YouTube cookies，**无需用户看到或了解这个过程**。

## 📍 访问方式

### 隐藏的管理入口

管理页面对普通用户**完全隐藏**，只有知道 URL 的管理员才能访问：

```
https://your-domain.com/admin
```

- ✅ 不在导航栏显示
- ✅ 不在首页提及
- ✅ 仅通过直接 URL 访问
- ✅ 建议添加身份验证（见下文）

## 🔐 推荐：添加简单身份验证

为了增加安全性，建议使用以下方法之一：

### 方法 1: Nginx 基本认证（最简单）

在 Nginx 配置中添加：

```nginx
location /admin {
    auth_basic "Admin Area";
    auth_basic_user_file /etc/nginx/.htpasswd;
    proxy_pass http://localhost:3000;
}

location /api/admin {
    auth_basic "Admin API";
    auth_basic_user_file /etc/nginx/.htpasswd;
    proxy_pass http://localhost:8000;
}
```

生成密码文件：

```bash
sudo apt-get install apache2-utils
sudo htpasswd -c /etc/nginx/.htpasswd admin
# 输入密码
sudo nginx -t
sudo systemctl reload nginx
```

### 方法 2: 使用环境变量密钥

修改 `backend/app/api/admin.py`：

```python
import os
from fastapi import Header, HTTPException

ADMIN_SECRET = os.getenv("ADMIN_SECRET", "change-me-in-production")

def verify_admin_token(x_admin_secret: str = Header(None)) -> bool:
    if x_admin_secret != ADMIN_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return True

@router.post("/cookies/upload")
async def upload_cookies(
    file: UploadFile = File(...),
    authenticated: bool = Depends(verify_admin_token)
):
    # ... 现有代码
```

然后在 `.env` 中设置：

```bash
ADMIN_SECRET=your-strong-secret-here-$(openssl rand -hex 32)
```

前端请求时添加 header：

```javascript
const response = await fetch(`${API_URL}/api/admin/cookies/upload`, {
  method: 'POST',
  headers: {
    'X-Admin-Secret': 'your-secret-here'
  },
  body: formData,
});
```

## 📋 使用流程

### 步骤 1: 导出浏览器 Cookies

1. 在 **Edge/Chrome** 浏览器安装扩展：
   - 名称: **Get cookies.txt LOCALLY**
   - 链接: https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc

2. 访问 **YouTube.com** 并登录你的 Google 账号

3. 点击扩展图标 → **Export** → 自动下载 `youtube.com_cookies.txt`

### 步骤 2: 上传到服务器

#### 方式 A: 通过 Web 界面（推荐）

1. 访问 `https://your-domain.com/admin`
2. 查看当前 cookies 状态
3. 点击"选择文件"，选择刚才下载的 `youtube.com_cookies.txt`
4. 点击"上传 Cookies"
5. 看到成功提示即完成

**优点：**
- ✅ 无需 SSH 访问
- ✅ 自动备份旧文件
- ✅ 即时生效
- ✅ 可在任何设备上操作

#### 方式 B: 通过 API（自动化脚本）

适合定期自动更新：

```bash
#!/bin/bash
# update_cookies.sh

DOMAIN="https://your-domain.com"
COOKIES_FILE="/path/to/downloaded/youtube.com_cookies.txt"
ADMIN_SECRET="your-admin-secret"

curl -X POST "${DOMAIN}/api/admin/cookies/upload" \
  -H "X-Admin-Secret: ${ADMIN_SECRET}" \
  -F "file=@${COOKIES_FILE}"
```

设置 cron 定时任务：

```cron
# 每周日凌晨 3 点更新 cookies（需要先导出文件）
0 3 * * 0 /path/to/update_cookies.sh
```

#### 方式 C: 直接通过 Docker（需要 SSH）

如果你有服务器 SSH 访问权限：

```bash
# 1. 上传文件到服务器
scp youtube.com_cookies.txt user@server:/tmp/youtube.txt

# 2. 复制到 Docker 容器
ssh user@server
docker cp /tmp/youtube.txt video-qa-celery:/app/cookies/youtube.txt

# 3. 重启 Celery（可选，会自动重新加载）
docker restart video-qa-celery
```

## 📊 监控 Cookies 状态

### 通过 Web 界面查看

访问 `https://your-domain.com/admin`，页面会显示：

- ✅ Cookies 文件是否存在
- 📅 最后更新时间
- 📦 文件大小
- ⏰ 文件年龄（小时）
- ⚠️ 超过 7 天会显示警告

### 通过 API 查询

```bash
curl https://your-domain.com/api/admin/cookies/status

# 响应示例：
{
  "exists": true,
  "last_modified": "2025-10-04T08:00:00",
  "file_size": 3020,
  "age_hours": 72.5
}
```

### 设置监控告警

使用 cron + 脚本监控：

```bash
#!/bin/bash
# check_cookies_age.sh

STATUS=$(curl -s https://your-domain.com/api/admin/cookies/status)
AGE=$(echo $STATUS | jq -r '.age_hours')

if (( $(echo "$AGE > 168" | bc -l) )); then
  # 发送告警邮件或通知
  echo "⚠️ YouTube Cookies 已超过 7 天，请更新！" | \
    mail -s "Cookies Alert" admin@your-domain.com
fi
```

## 🔄 更新频率建议

| 使用场景 | 推荐频率 | 说明 |
|---------|---------|------|
| 低流量 | 每月 1 次 | 每月处理 < 100 个视频 |
| 中流量 | 每周 1 次 | 每周处理 100-1000 个视频 |
| 高流量 | 每 3 天 1 次 | 每天处理 > 100 个视频 |
| 关键业务 | 每天 1 次 | 不能容忍下载失败 |

**关键指标：**
- 如果出现 "Sign in to confirm you're not a bot" 错误 → 立即更新
- Cookies 年龄超过 7 天 → 建议更新
- Cookies 年龄超过 30 天 → 必须更新

## 🛠️ 故障排查

### 问题 1: 上传后仍然报错 "bot detection"

**可能原因：**
- Cookies 文件格式不正确
- YouTube 账号被限制
- IP 地址被标记

**解决方案：**
```bash
# 1. 检查文件格式
head -5 /path/to/youtube.txt
# 应该看到: # Netscape HTTP Cookie File

# 2. 尝试使用不同的 Google 账号导出

# 3. 检查服务器 IP 是否被 YouTube 限制
curl -I https://www.youtube.com
```

### 问题 2: Web 界面上传失败

**检查步骤：**
```bash
# 1. 检查 API 服务状态
docker logs video-qa-api

# 2. 检查容器内文件权限
docker exec video-qa-celery ls -la /app/cookies/

# 3. 检查磁盘空间
docker exec video-qa-celery df -h

# 4. 手动测试 API
curl -X POST http://localhost:8000/api/admin/cookies/upload \
  -F "file=@youtube.txt"
```

### 问题 3: Cookies 文件丢失

**可能原因：**
- 容器重启导致文件丢失（未使用持久化卷）

**解决方案：**

检查 `docker-compose.yml` 是否配置了持久化卷：

```yaml
services:
  celery_worker:
    volumes:
      - cookies_data:/app/cookies  # 持久化存储

volumes:
  cookies_data:  # 定义卷
```

如果没有，添加后重新部署：

```bash
docker-compose down
docker-compose up -d
# 重新上传 cookies
```

## 🔒 安全最佳实践

1. **限制访问**
   - ✅ 使用 Nginx 基本认证
   - ✅ 或使用 API 密钥验证
   - ✅ 限制 IP 白名单（如果固定办公网络）

2. **定期轮换**
   - ✅ 每周更新 cookies
   - ✅ 使用不同的 Google 账号导出

3. **监控日志**
   - ✅ 记录所有 cookies 上传操作
   - ✅ 监控异常登录尝试

4. **备份策略**
   - ✅ 系统自动备份旧 cookies
   - ✅ 保留最近 10 个备份文件

## 📝 生产环境检查清单

部署前确认：

- [ ] 移除前端导航栏的"管理"链接 ✅
- [ ] 配置 Nginx 基本认证或 API 密钥
- [ ] 设置 cookies 持久化卷
- [ ] 配置监控告警（cookies 年龄）
- [ ] 准备好 cookies 文件
- [ ] 测试 `/admin` 页面访问
- [ ] 测试文件上传功能
- [ ] 验证 YouTube 视频下载功能

## 💡 高级技巧

### 自动化 Cookies 导出（实验性）

使用 Playwright 自动化浏览器操作：

```python
# auto_export_cookies.py
from playwright.sync_api import sync_playwright
import json

def export_youtube_cookies():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()

        # 加载已登录的浏览器状态
        page = context.new_page()
        page.goto('https://www.youtube.com')

        # 获取 cookies
        cookies = context.cookies()

        # 转换为 Netscape 格式
        with open('youtube.txt', 'w') as f:
            f.write("# Netscape HTTP Cookie File\n")
            for cookie in cookies:
                if 'youtube.com' in cookie['domain']:
                    # 写入 Netscape 格式
                    pass

        browser.close()

export_youtube_cookies()
```

### 使用多个 Cookies 轮换

修改 `indexing.py` 支持 cookies 池：

```python
import random
from pathlib import Path

def get_random_cookies_file():
    """从 cookies 池中随机选择一个"""
    cookies_files = list(COOKIES_DIR.glob("youtube_*.txt"))
    if cookies_files:
        return random.choice(cookies_files)
    return COOKIES_DIR / "youtube.txt"
```

## 📞 需要帮助？

如果遇到问题：

1. 查看日志：`docker logs video-qa-celery`
2. 检查 API 文档：http://your-domain.com/docs
3. 查看备份文件：`docker exec video-qa-celery ls -la /app/cookies/`

---

**最后更新：** 2025-10-04
