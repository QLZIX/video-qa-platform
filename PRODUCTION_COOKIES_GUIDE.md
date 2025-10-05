# 生产环境 Cookies 管理指南

## 概述

在生产环境部署时，YouTube cookies 管理采用以下方案：

- **开发环境**：直接从本地文件系统读取 `backend/cookies/youtube.txt`
- **生产环境**：通过 Web 管理界面上传和更新 cookies 文件

## 架构设计

```
┌─────────────────┐
│  管理员浏览器     │
│  (Get cookies)  │
└────────┬────────┘
         │ 1. 导出 cookies.txt
         ↓
┌─────────────────┐
│   管理页面       │
│  /admin         │
└────────┬────────┘
         │ 2. 上传文件
         ↓
┌─────────────────┐
│  API 端点       │
│  /api/admin/... │
└────────┬────────┘
         │ 3. 保存到容器
         ↓
┌─────────────────┐
│  /app/cookies/  │
│  youtube.txt    │
└────────┬────────┘
         │ 4. yt-dlp 读取
         ↓
┌─────────────────┐
│  YouTube 下载   │
│  (绕过 bot)     │
└─────────────────┘
```

## API 端点

### 1. 查看 Cookies 状态

```bash
GET /api/admin/cookies/status
```

**响应示例：**
```json
{
  "exists": true,
  "last_modified": "2025-10-04T08:00:00",
  "file_size": 3020,
  "age_hours": 12.5
}
```

### 2. 上传 Cookies 文件

```bash
POST /api/admin/cookies/upload
Content-Type: multipart/form-data

file: youtube.txt
admin_token: (可选)
```

**响应示例：**
```json
{
  "status": "success",
  "message": "Cookies file uploaded successfully",
  "file_size": 3020,
  "uploaded_at": "2025-10-04T08:00:00"
}
```

### 3. 删除 Cookies 文件

```bash
DELETE /api/admin/cookies
```

## 使用步骤

### 方式 1: 通过 Web 界面（推荐）

1. **访问管理页面**
   - 开发环境：http://localhost:3000/admin
   - 生产环境：https://your-domain.com/admin

2. **导出浏览器 Cookies**
   - 在 Edge/Chrome 中安装 "Get cookies.txt LOCALLY" 扩展
   - 访问 https://www.youtube.com 并登录
   - 点击扩展图标 → "Export" → 下载 `youtube.com_cookies.txt`

3. **上传文件**
   - 在管理页面点击 "选择文件"
   - 选择刚才下载的 cookies 文件
   - 点击 "上传 Cookies"

4. **验证**
   - 页面会显示上传成功
   - 系统自动备份旧文件
   - 立即生效，无需重启

### 方式 2: 通过 API（自动化）

```bash
# 1. 导出 cookies（手动或使用浏览器自动化工具）

# 2. 上传文件
curl -X POST http://your-domain.com/api/admin/cookies/upload \
  -F "file=@youtube.com_cookies.txt"

# 3. 检查状态
curl http://your-domain.com/api/admin/cookies/status
```

### 方式 3: 通过 Docker Volume（服务器直接访问）

```bash
# 如果有 SSH 访问权限
docker cp youtube.txt video-qa-celery:/app/cookies/youtube.txt
docker restart video-qa-celery
```

## 生产环境部署

### Docker Compose 配置

确保 `docker-compose.yml` 包含以下配置：

```yaml
services:
  api:
    volumes:
      - cookies_data:/app/cookies  # 使用持久化卷

  celery_worker:
    volumes:
      - cookies_data:/app/cookies  # 共享 cookies

volumes:
  cookies_data:  # 持久化存储
```

### 环境变量

无需特殊环境变量，cookies 目录会自动创建。

### 安全考虑

1. **访问控制**（TODO）
   - 当前版本：无身份验证
   - 建议：添加 JWT 或 OAuth2 认证
   - 生产环境：限制 `/admin/*` 路由访问

2. **文件验证**
   - 自动验证文件格式（Netscape 格式）
   - 拒绝非文本文件
   - 限制文件大小（默认 10MB）

3. **备份策略**
   - 上传新文件时自动备份旧文件
   - 备份文件命名：`youtube.txt.backup.YYYYMMDD_HHMMSS`
   - 删除时也会备份：`youtube.txt.deleted.YYYYMMDD_HHMMSS`

## 维护建议

### 定期更新 Cookies

YouTube cookies 会过期，建议：

- **每周更新一次**（推荐）
- **监控上传时间**：管理页面会显示文件年龄
- **超过 7 天**：页面会显示警告

### 自动化更新（高级）

可以使用 Selenium 或 Playwright 自动化：

```python
# 示例：自动导出和上传
from selenium import webdriver
import requests

# 1. 使用 Selenium 登录 YouTube
# 2. 导出 cookies
# 3. 调用上传 API
files = {'file': open('youtube.txt', 'rb')}
response = requests.post(
    'https://your-domain.com/api/admin/cookies/upload',
    files=files
)
```

### 监控和告警

建议添加监控：

```python
# Cron 任务：检查 cookies 年龄
import requests

response = requests.get('https://your-domain.com/api/admin/cookies/status')
data = response.json()

if data['age_hours'] > 168:  # 7 days
    send_alert("Cookies 已超过 7 天，请更新！")
```

## 故障排查

### 问题：上传后仍然报 bot 检测错误

**可能原因：**
1. Cookies 已过期
2. YouTube 账号被限制
3. IP 地址被标记

**解决方案：**
1. 重新登录 YouTube 并导出新 cookies
2. 使用不同的 Google 账号
3. 考虑使用代理或 VPN

### 问题：无法上传文件

**检查：**
```bash
# 1. 检查容器权限
docker exec video-qa-api ls -la /app/cookies/

# 2. 检查磁盘空间
docker exec video-qa-api df -h

# 3. 查看日志
docker logs video-qa-api
```

### 问题：API 返回 404

**检查：**
1. 确认 API 服务已启动：`docker-compose ps`
2. 检查路由注册：访问 http://localhost:8000/docs
3. 查看 `app/main.py` 确认 admin 路由已注册

## 完整示例

### 开发环境测试

```bash
# 1. 启动服务
docker-compose up -d

# 2. 访问管理页面
open http://localhost:3000/admin

# 3. 上传 cookies 文件
# (通过 Web 界面)

# 4. 测试视频下载
# 访问 http://localhost:3000
# 输入 YouTube URL 并提交
```

### 生产环境部署

```bash
# 1. 部署应用
docker-compose -f docker-compose.prod.yml up -d

# 2. 配置反向代理（Nginx）
# 确保 /admin 路由可访问

# 3. 首次配置 cookies
# 访问 https://your-domain.com/admin
# 上传 cookies 文件

# 4. 设置定期更新提醒（可选）
# 添加 cron 任务检查 cookies 年龄
```

## 未来改进

- [ ] 添加管理员身份验证
- [ ] 支持多个 cookies 文件（AB 测试）
- [ ] 自动检测 cookies 过期
- [ ] 集成浏览器自动化导出
- [ ] 支持 cookies 轮换策略
- [ ] 添加操作日志审计

## 参考链接

- [Get cookies.txt LOCALLY 扩展](https://chrome.google.com/webstore/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc)
- [yt-dlp Cookies 文档](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp)
- [YouTube Cookies 导出技巧](https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies)
