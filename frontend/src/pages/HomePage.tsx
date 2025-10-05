import { Link } from 'react-router-dom'

export default function HomePage() {
  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
      <div className="text-center">
        <h1 className="text-4xl font-bold text-gray-900 mb-4">
          视频问答平台
        </h1>
        <p className="text-xl text-gray-600 mb-8">
          基于 YouTube 视频的智能问答系统
        </p>

        <div className="grid md:grid-cols-2 gap-6 max-w-4xl mx-auto mt-12">
          <Link
            to="/videos"
            className="bg-white p-6 rounded-lg shadow hover:shadow-lg transition-shadow"
          >
            <h2 className="text-2xl font-semibold mb-2">视频库</h2>
            <p className="text-gray-600">
              添加和管理 YouTube 视频,构建您的知识库
            </p>
          </Link>

          <Link
            to="/chat"
            className="bg-white p-6 rounded-lg shadow hover:shadow-lg transition-shadow"
          >
            <h2 className="text-2xl font-semibold mb-2">智能问答</h2>
            <p className="text-gray-600">
              基于视频内容提问,获取精准答案和视频片段
            </p>
          </Link>
        </div>
      </div>
    </div>
  )
}
