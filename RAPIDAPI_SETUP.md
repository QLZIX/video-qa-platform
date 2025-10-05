# RapidAPI 集成设置指南

## ✅ 已完成的集成工作

1. **RapidAPI 服务层**: `backend/app/services/rapidapi_youtube_service.py`
2. **多级降级策略**: 自动从 RapidAPI → YouTube API → yt-dlp → Whisper
3. **环境变量配置**: 已添加到 `backend/app/config.py` 和 `.env.example`

## 🔧 当前状态

你的 `.env` 文件已配置:
```bash
RAPIDAPI_KEY=5312e92d99msh309760e8d870a35p157630jsn60c69e5a32c3
RAPIDAPI_HOST=youtube-media-downloader.p.rapidapi.com
```

## ⚠️ 重要提示: 端点配置

RapidAPI 的 YouTube Media Downloader API 端点可能因供应商而异。你需要:

### 步骤 1: 确认正确的 API 端点

1. 访问你的 RapidAPI 控制台: https://rapidapi.com/DataFanatic/api/youtube-media-downloader
2. 查看 **Endpoints** 标签页
3. 找到以下功能的端点:
   - 获取视频信息 (Video Info/Details)
   - 获取字幕列表 (Subtitles List)
   - 获取字幕内容 (Subtitles Content)

### 步骤 2: 更新服务代码

在 `backend/app/services/rapidapi_youtube_service.py` 中更新端点:

```python
# 示例: 如果 API 文档显示端点是 /api/info
def get_video_info(self, video_id: str):
    endpoint = "/api/info"  # 替换为实际端点
    params = {"videoId": video_id}  # 或 "id", "url" 等，根据文档
    # ...
```

## 🧪 测试步骤

### 方法 1: 使用 RapidAPI Playground (推荐)

1. 访问 https://rapidapi.com/DataFanatic/api/youtube-media-downloader/playground
2. 在 Playground 中测试端点
3. 使用测试视频 ID: `dQw4w9WgXcQ`
4. 查看成功的请求格式和响应结构
5. 将工作的端点和参数更新到代码中

### 方法 2: 手动测试 (使用 curl)

```bash
# 替换 {endpoint} 和参数为实际值
curl -X GET "https://youtube-media-downloader.p.rapidapi.com/{endpoint}?videoId=dQw4w9WgXcQ" \
  -H "x-rapidapi-key: 5312e92d99msh309760e8d870a35p157630jsn60c69e5a32c3" \
  -H "x-rapidapi-host: youtube-media-downloader.p.rapidapi.com"
```

### 方法 3: Python 测试脚本

使用 `test_rapidapi_simple.py` 并更新端点:

```python
# 在文件中修改这一行
url = f"https://{RAPIDAPI_HOST}/{正确的端点}"
params = {"正确的参数名": TEST_VIDEO_ID}
```

## 📋 常见端点模式

根据经验，YouTube API 常见的端点格式:

| 功能 | 可能的端点 | 可能的参数 |
|------|-----------|-----------|
| 视频信息 | `/info`, `/video/info`, `/details` | `videoId`, `id`, `url` |
| 字幕列表 | `/subtitles`, `/captions/list` | `videoId`, `id` |
| 字幕内容 | `/subtitles/{lang}`, `/captions` | `videoId`, `lang` |

## 🚀 启用 RapidAPI 后的效果

一旦正确配置:

1. **自动绕过 Bot 检测**: 不再需要手动更新 cookies
2. **优先级使用**:
   - ✅ RapidAPI (如果配置且可用)
   - ✅ YouTube Data API (免费配额)
   - ✅ yt-dlp + cookies (备用方案)
3. **透明降级**: 失败时自动切换到下一个方法
4. **日志记录**: 所有尝试和降级都会被记录

## 🔍 故障排除

### 问题: 404 Not Found
- **原因**: 端点路径不正确
- **解决**: 查看 RapidAPI 文档确认正确端点

### 问题: 403 Forbidden
- **原因**: API Key 错误或订阅过期
- **解决**: 检查 RapidAPI 控制台的订阅状态

### 问题: 429 Too Many Requests
- **原因**: 超出 API 配额
- **解决**: 升级套餐或等待配额重置

## 📊 当前降级策略

即使 RapidAPI 未配置或失败，系统仍然正常工作:

```
视频元数据获取:
  1. RapidAPI ❌ (端点待确认)
  ↓
  2. YouTube Data API ✅ (已配置)
  ↓
  3. yt-dlp + cookies ✅ (备用)

字幕获取:
  1. RapidAPI ❌ (端点待确认)
  ↓
  2. yt-dlp + cookies ✅
  ↓
  3. youtube-transcript-api ✅
  ↓
  4. OpenAI Whisper ✅ (最终备用)
```

## 📝 下一步操作

1. ✅ 环境变量已配置
2. ⏳ 访问 RapidAPI 文档确认端点
3. ⏳ 在 RapidAPI Playground 测试
4. ⏳ 更新 `rapidapi_youtube_service.py` 中的端点
5. ⏳ 运行测试验证

## 📚 参考资源

- RapidAPI 控制台: https://rapidapi.com/DataFanatic/api/youtube-media-downloader
- 集成文档: `backend/docs/rapidapi-integration.md`
- 测试脚本: `test_rapidapi_simple.py`
