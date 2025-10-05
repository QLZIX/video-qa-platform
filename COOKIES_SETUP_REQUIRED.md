# ⚠️ 需要配置 YouTube Cookies

## 当前问题

你看到了这个错误：
```
All transcription methods failed. Last error: ERROR: [youtube] 5NubJ2ThK_U:
Sign in to confirm you're not a bot.
```

这是因为 **YouTube cookies 文件不完整或已过期**。

## 🔍 为什么需要 Cookies？

YouTube 对视频下载有 bot 检测机制。系统使用 3 种方法获取转录：

1. **YouTube 字幕** (yt-dlp) - 需要 cookies ⚠️
2. **YouTube Transcript API** - 无需 cookies，但很多视频没有字幕
3. **Whisper 转录** - 需要下载音频，需要 cookies ⚠️

**如果没有有效的 cookies，大部分视频都会处理失败！**

## ✅ 解决方案：更新 Cookies

### 步骤 1: 安装浏览器扩展

在 **Edge/Chrome** 浏览器中安装：
- 扩展名称: **Get cookies.txt LOCALLY**
- 下载链接: https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc

### 步骤 2: 导出 Cookies

1. 访问 **https://www.youtube.com** 并**登录你的 Google 账号**
   - ⚠️ 必须登录！未登录的 cookies 无效

2. 点击扩展图标

3. 选择 **Export** → 自动下载 `youtube.com_cookies.txt`

### 步骤 3: 更新项目中的 Cookies

#### 开发环境（本地）

**方式 A: 使用自动化脚本（推荐）**

双击运行：
```
update_cookies.bat
```

脚本会自动：
- 查找下载的 cookies 文件
- 复制到项目目录
- 重启 Celery 服务

**方式 B: 手动复制**

1. 将下载的 `youtube.com_cookies.txt` 重命名为 `youtube.txt`
2. 复制到 `backend/cookies/youtube.txt`（覆盖原文件）
3. 重启服务：
   ```bash
   docker-compose restart celery_worker
   ```

#### 生产环境（服务器）

访问隐藏的管理页面：
```
https://your-domain.com/admin
```

1. 查看当前 cookies 状态
2. 上传刚才导出的 `youtube.com_cookies.txt`
3. 自动生效，无需重启

## 🧪 测试 Cookies 是否有效

运行测试脚本：

```bash
docker exec video-qa-celery python -c "
from pathlib import Path
import yt_dlp

cookies_file = Path('/app/cookies/youtube.txt')
print(f'Cookies 文件存在: {cookies_file.exists()}')
print(f'文件大小: {cookies_file.stat().st_size if cookies_file.exists() else 0} bytes')

# 测试下载
ydl_opts = {
    'quiet': True,
    'cookiefile': str(cookies_file),
    'extractor_args': {
        'youtube': {
            'player_client': ['android'],
        }
    }
}

try:
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info('https://www.youtube.com/watch?v=dQw4w9WgXcQ', download=False)
        print('✅ Cookies 有效！可以访问 YouTube')
except Exception as e:
    print(f'❌ Cookies 无效: {e}')
"
```

## 📊 如何判断 Cookies 是否过期？

### 方法 1: 查看文件大小

```bash
ls -lh backend/cookies/youtube.txt
```

- **< 2 KB**: 很可能无效（只有基本 cookies）
- **> 5 KB**: 正常（包含登录信息）
- **> 10 KB**: 完整（推荐）

### 方法 2: 查看文件内容

```bash
head -30 backend/cookies/youtube.txt
```

应该包含这些重要 cookies：
- ✅ `VISITOR_INFO1_LIVE`
- ✅ `__Secure-1PSID`
- ✅ `__Secure-3PSID`
- ✅ `LOGIN_INFO`
- ✅ `SID`
- ✅ `HSID`

**如果缺少 `__Secure` 或 `LOGIN_INFO` cookies，说明未登录！**

### 方法 3: 检查管理页面

访问 http://localhost:3000/admin

查看：
- Cookies 文件年龄
- 文件大小
- 最后更新时间

## 🔄 维护建议

### 定期更新频率

| 使用场景 | 更新频率 | 原因 |
|---------|---------|------|
| 开发测试 | 每周 | Cookies 会过期 |
| 生产环境 | 每 3-7 天 | 防止 YouTube 检测 |
| 高频使用 | 每天 | 减少被限制风险 |

### 自动化更新（可选）

创建定时任务每周自动提醒：

```bash
# crontab -e
0 9 * * 1 echo "提醒：更新 YouTube cookies" | mail -s "Cookies 提醒" your@email.com
```

## ❓ 常见问题

### Q: 更新 cookies 后仍然报错？

**A:** 检查以下几点：

1. **确认已登录 YouTube**
   - 重新访问 youtube.com
   - 确认右上角显示你的头像
   - 重新导出 cookies

2. **检查文件大小**
   ```bash
   ls -lh backend/cookies/youtube.txt
   ```
   - 应该 > 5 KB
   - 如果很小，说明导出失败

3. **重启服务**
   ```bash
   docker-compose restart celery_worker
   ```

4. **查看日志**
   ```bash
   docker logs video-qa-celery --tail 50
   ```

### Q: 为什么有些视频可以处理，有些不行？

**A:** 这取决于视频的可用性：

- **有字幕的视频** → 可能不需要 cookies（使用 YouTube Transcript API）
- **无字幕的视频** → 必须需要 cookies（下载音频用 Whisper 转录）
- **受限视频** → 即使有 cookies 也可能失败

### Q: 我可以使用多个 Google 账号的 cookies 吗？

**A:** 可以，但建议：

1. 使用一个主账号的 cookies
2. 如果主账号被限制，切换到备用账号
3. 不要频繁切换（可能触发检测）

### Q: Cookies 会不会泄露我的账号？

**A:** 安全提示：

- ✅ 只在可信服务器上使用
- ✅ 定期更新 cookies
- ✅ 不要分享 cookies 文件
- ⚠️ Cookies 包含登录凭证，请妥善保管

## 🚀 快速修复流程

如果现在视频处理失败，按以下步骤快速修复：

```bash
# 1. 在浏览器导出 cookies
# (访问 youtube.com → 登录 → 使用扩展导出)

# 2. 运行更新脚本
./update_cookies.bat

# 3. 重试失败的视频
# 访问 http://localhost:3000/videos
# 找到失败的视频，点击 "重试"

# 4. 查看处理状态
# 刷新页面，状态应该变为 "processing" → "ready"
```

## 📞 仍然有问题？

如果按照上述步骤仍然无法解决：

1. **查看完整日志**
   ```bash
   docker logs video-qa-celery --tail 200
   ```

2. **检查 cookies 有效性**
   - 使用上面的测试脚本
   - 确认能访问 YouTube

3. **尝试不同的视频**
   - 有些视频可能有地区限制
   - 尝试公开的、无限制的视频

---

**更新时间：** 2025-10-04
**下次提醒更新：** 2025-10-11（7 天后）
