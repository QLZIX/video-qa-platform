/**
 * YouTube oEmbed API - 无需认证,获取视频元数据
 */
export interface YouTubeMetadata {
  videoId: string;
  title: string;
  thumbnail: string;
  author: string;
  hasSubtitles: boolean;
  duration?: number;
}

export interface SubtitleSegment {
  text: string;
  start: number;
  duration: number;
}

export interface VideoDataForUpload {
  videoId: string;
  title: string;
  thumbnail: string;
  author: string;
  duration: number;
  subtitles: SubtitleSegment[];
}

export async function getYouTubeMetadata(url: string): Promise<YouTubeMetadata | null> {
  const videoId = extractVideoId(url);
  if (!videoId) return null;

  try {
    // 使用oEmbed API (无需API key)
    const oembedUrl = `https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v=${videoId}&format=json`;
    const response = await fetch(oembedUrl);

    if (!response.ok) {
      throw new Error('Video not found or unavailable');
    }

    const data = await response.json();

    return {
      videoId,
      title: data.title,
      thumbnail: data.thumbnail_url,
      author: data.author_name,
      hasSubtitles: false, // 将在后续步骤检查
    };
  } catch (error) {
    console.error('Failed to fetch YouTube metadata:', error);
    return null;
  }
}

export function extractVideoId(url: string): string | null {
  const patterns = [
    /(?:youtube\.com\/watch\?v=|youtu\.be\/)([a-zA-Z0-9_-]{11})/,
    /youtube\.com\/embed\/([a-zA-Z0-9_-]{11})/,
  ];

  for (const pattern of patterns) {
    const match = url.match(pattern);
    if (match) return match[1];
  }

  return null;
}

/**
 * 从YouTube提取字幕 (客户端,无bot检测)
 * 使用YouTube的TimedText API
 */
export async function extractSubtitles(videoId: string): Promise<SubtitleSegment[]> {
  try {
    // 1. 获取字幕轨道列表
    const listUrl = `https://video.google.com/timedtext?type=list&v=${videoId}`;
    const listResponse = await fetch(listUrl);
    const listXml = await listResponse.text();

    // 检查是否有字幕
    if (!listXml.includes('<track') && !listXml.includes('lang_code')) {
      throw new Error('No subtitles available');
    }

    // 2. 解析字幕语言列表,优先选择英语或中文
    const parser = new DOMParser();
    const listDoc = parser.parseFromString(listXml, 'text/xml');
    const tracks = Array.from(listDoc.querySelectorAll('track'));

    if (tracks.length === 0) {
      throw new Error('No subtitle tracks found');
    }

    // 优先级: en > zh-Hans > zh-Hant > 第一个可用的
    let selectedLang = 'en';
    const langCodes = tracks.map(t => t.getAttribute('lang_code') || '');

    if (langCodes.includes('en')) {
      selectedLang = 'en';
    } else if (langCodes.includes('zh-Hans')) {
      selectedLang = 'zh-Hans';
    } else if (langCodes.includes('zh-Hant')) {
      selectedLang = 'zh-Hant';
    } else if (langCodes.includes('zh')) {
      selectedLang = 'zh';
    } else {
      selectedLang = langCodes[0];
    }

    // 3. 获取字幕内容
    const subtitleUrl = `https://video.google.com/timedtext?lang=${selectedLang}&v=${videoId}`;
    const subtitleResponse = await fetch(subtitleUrl);
    const subtitleXml = await subtitleResponse.text();

    // 4. 解析字幕XML
    const subtitleDoc = parser.parseFromString(subtitleXml, 'text/xml');
    const textElements = Array.from(subtitleDoc.querySelectorAll('text'));

    const segments: SubtitleSegment[] = textElements.map(elem => {
      const start = parseFloat(elem.getAttribute('start') || '0');
      const duration = parseFloat(elem.getAttribute('dur') || '0');
      const text = elem.textContent || '';

      // 解码HTML实体
      const decoded = decodeHTMLEntities(text);

      return {
        text: decoded,
        start: start,
        duration: duration,
      };
    });

    return segments;

  } catch (error) {
    console.error('Failed to extract subtitles:', error);
    throw error;
  }
}

/**
 * 解码HTML实体 (如 &amp; -> &)
 */
function decodeHTMLEntities(text: string): string {
  const textarea = document.createElement('textarea');
  textarea.innerHTML = text;
  return textarea.value;
}

/**
 * 完整的视频数据提取 (元数据 + 字幕)
 *
 * 注意: 由于CORS限制,浏览器无法直接访问video.google.com
 * 因此字幕提取将在服务器端完成
 */
export async function extractCompleteVideoData(url: string): Promise<VideoDataForUpload | null> {
  const videoId = extractVideoId(url);
  if (!videoId) return null;

  try {
    // 1. 获取元数据
    const metadata = await getYouTubeMetadata(url);
    if (!metadata) {
      throw new Error('Failed to fetch metadata');
    }

    // 2. 字幕提取 - 由于CORS限制,暂时跳过客户端提取
    // 字幕将在服务器端通过cookies提取
    const subtitles: SubtitleSegment[] = [];
    console.log('⚠️ 客户端字幕提取受CORS限制,将由服务器端处理');

    // 3. 获取视频时长
    const duration = await getVideoDuration(videoId);

    return {
      videoId,
      title: metadata.title,
      thumbnail: metadata.thumbnail,
      author: metadata.author,
      duration,
      subtitles,  // 空数组,触发服务器端提取
    };

  } catch (error) {
    console.error('Failed to extract complete video data:', error);
    return null;
  }
}

/**
 * 获取视频时长
 * 注意:oEmbed API不返回时长,需要其他方法
 */
async function getVideoDuration(videoId: string): Promise<number> {
  // 简化方案:返回0,让服务器端处理
  // 完整方案需要使用YouTube IFrame API或Data API
  return 0;
}
