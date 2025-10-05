# YouTube Cookies Directory

## ⚠️ 重要安全提示

这个目录用于存放 YouTube cookies 文件,以绕过 bot 检测。

**敏感信息**: Cookies 包含你的 Google 账号登录信息
- ✅ 此目录已在 `.gitignore` 中排除
- ✅ 不会被提交到 Git
- ✅ Docker 以只读模式挂载

## 📁 文件放置

将导出的 cookies 文件放在这个目录,支持两种格式:

### 方式 A: Netscape 格式 (推荐)
```
backend/cookies/
├── README.md          # 本文件
└── youtube.txt        # Netscape 格式 cookies
```

### 方式 B: JSON 格式 (自动转换)
```
backend/cookies/
├── README.md          # 本文件
└── youtube.json       # JSON 格式 cookies (会自动转换为 youtube.txt)
```

**自动转换机制**:
- 如果存在 `youtube.txt` → 直接使用
- 如果只有 `youtube.json` → 启动时自动转换为 `youtube.txt`
- 无需手动转换,系统会处理

## 🔧 如何获取 Cookies

详细步骤请查看: [YOUTUBE_COOKIES_SETUP.md](../../YOUTUBE_COOKIES_SETUP.md)

快速步骤:
1. 安装浏览器扩展 "Get cookies.txt" (Chrome/Edge/Firefox)
2. 登录 YouTube
3. 访问任意 YouTube 视频
4. 点击扩展导出 cookies
5. 保存为 `youtube.txt` 并放到此目录

## ✅ 验证配置

```bash
# 检查文件是否存在
ls -la backend/cookies/youtube.txt

# 检查权限(应该是 600 或 644)
stat backend/cookies/youtube.txt

# 重启容器以应用 cookies
docker-compose restart api celery_worker
```

## 🔄 更新 Cookies

Cookies 会过期(通常 1-2 周),需要定期更新:

1. 重新导出 cookies
2. 替换 `youtube.txt`
3. 重启容器

## 🚫 注意事项

- **不要分享**: 不要将 cookies 文件分享给他人
- **不要提交**: 确保此文件不会被提交到 Git
- **使用专用账号**: 建议使用专门的 Google 账号
- **定期检查**: 如果视频处理失败,检查 cookies 是否过期
