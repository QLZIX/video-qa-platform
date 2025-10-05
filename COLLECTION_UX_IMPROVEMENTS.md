# 智能采集用户体验改进

## 已完成的改进 ✅

### 1. 搜索结果选择控制

**问题**: 之前搜索后自动全选所有视频，用户无法控制

**改进**:
- ✅ 搜索后默认不选择任何视频（用户主动选择）
- ✅ 添加"全选"按钮 - 快速选择所有搜索结果
- ✅ 添加"取消全选"按钮 - 快速清除所有选择
- ✅ 保留单个视频的勾选/取消勾选功能

**位置**: `frontend/src/pages/CollectionPage.tsx`

**UI布局**:
```
[搜索结果 (N 个视频)]  [已选择 X 个视频] [全选] [取消全选] [开始采集 (X)]
```

### 2. 进度页面导航

**问题**: 用户从进度页面点击其他按钮后，无法返回该采集任务

**改进**:
- ✅ 在标题左侧添加返回箭头按钮
- ✅ 点击返回到智能采集配置页面
- ✅ 保留底部的"新建采集"和"查看视频库"按钮

**位置**: `frontend/src/pages/CollectionProgressPage.tsx`

**UI布局**:
```
[← 返回箭头] 采集进度  [状态徽章]
```

## 功能说明

### 智能采集工作流程

1. **配置阶段** (`/collection`)
   - 输入关键词（每行一个）
   - 配置搜索参数
   - 点击"搜索视频"

2. **选择阶段**
   - 查看搜索结果
   - 使用"全选"快速选择所有视频
   - 或手动勾选需要的视频
   - 使用"取消全选"清除选择
   - 点击"开始采集"

3. **监控阶段** (`/collection/:id/progress`)
   - 实时查看总进度
   - 查看当前处理的视频
   - 查看成功/失败/跳过统计
   - 点击左上角箭头返回配置页面
   - 或等待完成后操作

## 技术细节

### 前端改动

#### CollectionPage.tsx
```typescript
// 新增函数
const selectAll = () => {
  setSelectedVideos(new Set(searchResults.map(v => v.video_id)))
}

const deselectAll = () => {
  setSelectedVideos(new Set())
}

// 修改搜索后行为
const data = await response.json()
setSearchResults(data.videos)
// 不再自动全选
setSelectedVideos(new Set())
```

#### CollectionProgressPage.tsx
```tsx
// 添加返回按钮
<button
  onClick={() => navigate('/collection')}
  className="text-gray-600 hover:text-gray-900"
  title="返回智能采集"
>
  <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
  </svg>
</button>
```

## 注意事项

### YouTube Bot 检测问题

从日志可以看到，批量采集时容易触发YouTube的bot检测:

```
ERROR: [youtube] xxxxx: Sign in to confirm you're not a bot
```

**原因**:
- 大量并发请求
- Cookies过期或无效
- IP被标记

**建议**:
1. 确保在 `/admin` 页面上传有效的YouTube cookies
2. 批量采集时不要选择太多视频（建议 < 50个）
3. 如果遇到大量失败，等待一段时间后重试

### 失败视频处理

- 失败的视频会在视频库中显示错误信息
- 可以单独重新添加失败的视频
- 监控任务会正确统计失败数量
- 不会影响其他视频的处理

## 用户指南

### 如何使用智能采集

1. **访问智能采集页面**
   - 点击导航栏的"智能采集"

2. **配置搜索**
   ```
   关键词：
   python tutorial
   machine learning

   每个关键词: 30个视频
   时长: 5-60分钟
   ☑ 必须有字幕
   ```

3. **搜索和选择**
   - 点击"搜索视频"
   - 等待搜索完成（显示结果）
   - 点击"全选"选择所有视频
   - 或手动勾选需要的视频
   - 查看"已选择 X 个视频"

4. **开始采集**
   - 点击"开始采集 (X)"
   - 自动跳转到进度页面

5. **监控进度**
   - 实时查看总进度条
   - 查看成功/失败/跳过统计
   - 查看当前处理的视频
   - 每3秒自动刷新

6. **完成后操作**
   - 点击"查看视频库"查看新添加的视频
   - 点击"新建采集"开始新的批量采集
   - 点击左上角箭头返回配置页面

## 已知限制

1. **YouTube API配额**: 每日10,000 units，约可搜索1500个视频
2. **并发处理**: Celery按顺序处理，避免资源耗尽
3. **Bot检测**: 大量请求可能触发，需要有效cookies
4. **处理时间**: 每个视频1-3分钟，100个视频约30-60分钟

---

**更新日期**: 2025-10-05
**状态**: ✅ 已完成
**相关文件**:
- `frontend/src/pages/CollectionPage.tsx`
- `frontend/src/pages/CollectionProgressPage.tsx`
