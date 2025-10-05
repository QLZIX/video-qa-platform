import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

interface SearchedVideo {
  video_id: string
  title: string
  duration: number
  view_count: number
  has_captions: boolean
  thumbnail: string
  channel: string
}

export default function CollectionPage() {
  const navigate = useNavigate()
  const [keywords, setKeywords] = useState('')
  const [videosPerKeyword, setVideosPerKeyword] = useState(50)
  const [minDuration, setMinDuration] = useState(5)
  const [maxDuration, setMaxDuration] = useState(60)
  const [requireCaptions, setRequireCaptions] = useState(true)
  const [searching, setSearching] = useState(false)
  const [searchResults, setSearchResults] = useState<SearchedVideo[]>([])
  const [selectedVideos, setSelectedVideos] = useState<Set<string>>(new Set())
  const [error, setError] = useState<string | null>(null)

  const handleSearch = async () => {
    const keywordList = keywords.split('\n').map(k => k.trim()).filter(k => k.length > 0)

    if (keywordList.length === 0) {
      setError('请输入至少一个关键词')
      return
    }

    setSearching(true)
    setError(null)

    try {
      const response = await fetch(`${API_URL}/api/collection/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          keywords: keywordList,
          videos_per_keyword: videosPerKeyword,
          min_duration: minDuration * 60,
          max_duration: maxDuration * 60,
          require_captions: requireCaptions,
          order: 'relevance'
        })
      })

      if (!response.ok) {
        const error = await response.json()
        throw new Error(error.detail || '搜索失败')
      }

      const data = await response.json()
      setSearchResults(data.videos)

      // Don't auto-select - let user choose
      setSelectedVideos(new Set())

    } catch (err) {
      setError(err instanceof Error ? err.message : '搜索失败')
    } finally {
      setSearching(false)
    }
  }

  const handleStartCollection = async () => {
    if (selectedVideos.size === 0) {
      setError('请选择至少一个视频')
      return
    }

    try {
      const response = await fetch(`${API_URL}/api/collection/batch-add`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          video_ids: Array.from(selectedVideos),
          keywords: keywords.split('\n').map(k => k.trim()).filter(k => k.length > 0)
        })
      })

      if (!response.ok) {
        const error = await response.json()
        throw new Error(error.detail || '启动采集失败')
      }

      const data = await response.json()

      // Navigate to progress page
      navigate(`/collection/${data.id}/progress`)

    } catch (err) {
      setError(err instanceof Error ? err.message : '启动采集失败')
    }
  }

  const toggleVideo = (videoId: string) => {
    setSelectedVideos(prev => {
      const newSet = new Set(prev)
      if (newSet.has(videoId)) {
        newSet.delete(videoId)
      } else {
        newSet.add(videoId)
      }
      return newSet
    })
  }

  const selectAll = () => {
    setSelectedVideos(new Set(searchResults.map(v => v.video_id)))
  }

  const deselectAll = () => {
    setSelectedVideos(new Set())
  }

  const formatDuration = (seconds: number) => {
    const mins = Math.floor(seconds / 60)
    return `${mins}分钟`
  }

  const formatViewCount = (count: number) => {
    if (count >= 1000000) {
      return `${(count / 1000000).toFixed(1)}M`
    } else if (count >= 1000) {
      return `${(count / 1000).toFixed(1)}K`
    }
    return count.toString()
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <h1 className="text-3xl font-bold mb-6">📚 智能视频库构建</h1>

      {/* Configuration Panel */}
      <div className="bg-white p-6 rounded-lg shadow mb-6">
        <h2 className="text-xl font-semibold mb-4">采集配置</h2>

        {/* Keywords */}
        <div className="mb-4">
          <label className="block text-sm font-medium text-gray-700 mb-2">
            关键词（每行一个）
          </label>
          <textarea
            value={keywords}
            onChange={(e) => setKeywords(e.target.value)}
            placeholder="machine learning&#10;deep learning&#10;neural networks"
            rows={5}
            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        {/* Settings Grid */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              每个关键词视频数
            </label>
            <input
              type="number"
              value={videosPerKeyword}
              onChange={(e) => setVideosPerKeyword(parseInt(e.target.value))}
              min={10}
              max={50}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              最短时长（分钟）
            </label>
            <input
              type="number"
              value={minDuration}
              onChange={(e) => setMinDuration(parseInt(e.target.value))}
              min={1}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              最长时长（分钟）
            </label>
            <input
              type="number"
              value={maxDuration}
              onChange={(e) => setMaxDuration(parseInt(e.target.value))}
              max={120}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div className="flex items-end">
            <label className="flex items-center">
              <input
                type="checkbox"
                checked={requireCaptions}
                onChange={(e) => setRequireCaptions(e.target.checked)}
                className="mr-2"
              />
              <span className="text-sm text-gray-700">必须有字幕</span>
            </label>
          </div>
        </div>

        {/* Actions */}
        <div className="flex gap-4">
          <button
            onClick={handleSearch}
            disabled={searching}
            className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-gray-400 disabled:cursor-not-allowed"
          >
            {searching ? '搜索中...' : '搜索视频'}
          </button>
        </div>

        {/* Error */}
        {error && (
          <div className="mt-4 p-3 bg-red-50 border border-red-200 text-red-700 rounded">
            {error}
          </div>
        )}
      </div>

      {/* Search Results */}
      {searchResults.length > 0 && (
        <div className="bg-white p-6 rounded-lg shadow">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xl font-semibold">
              搜索结果 ({searchResults.length} 个视频)
            </h2>
            <div className="flex gap-3 items-center">
              <span className="text-sm text-gray-600">
                已选择 {selectedVideos.size} 个视频
              </span>
              <button
                onClick={selectAll}
                className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 text-sm"
              >
                全选
              </button>
              <button
                onClick={deselectAll}
                className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 text-sm"
              >
                取消全选
              </button>
              <button
                onClick={handleStartCollection}
                disabled={selectedVideos.size === 0}
                className="px-6 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:bg-gray-400 disabled:cursor-not-allowed"
              >
                开始采集 ({selectedVideos.size})
              </button>
            </div>
          </div>

          <div className="space-y-3 max-h-[600px] overflow-y-auto">
            {searchResults.map((video) => (
              <div
                key={video.video_id}
                className="flex items-center gap-4 p-3 border border-gray-200 rounded hover:bg-gray-50 cursor-pointer"
                onClick={() => toggleVideo(video.video_id)}
              >
                <input
                  type="checkbox"
                  checked={selectedVideos.has(video.video_id)}
                  onChange={() => {}}
                  className="w-5 h-5"
                />
                <img
                  src={video.thumbnail}
                  alt={video.title}
                  className="w-32 h-20 object-cover rounded"
                />
                <div className="flex-1 min-w-0">
                  <h3 className="text-sm font-medium text-gray-900 truncate">
                    {video.title}
                  </h3>
                  <div className="flex gap-4 mt-1 text-xs text-gray-500">
                    <span>{video.channel}</span>
                    <span>{formatDuration(video.duration)}</span>
                    <span>{formatViewCount(video.view_count)} 观看</span>
                    {video.has_captions && <span className="text-green-600">✓ 字幕</span>}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
