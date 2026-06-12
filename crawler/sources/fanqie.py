"""
番茄小说爬虫
1. 支持 Cookie 持久化登录
2. 健壮的 HTML 解析（多层 fallback）
3. 字体解密：动态下载 woff2 + OCR 识别 + 静态字典兜底
"""

import re
import json
import time
from pathlib import Path
from typing import List, Optional, Dict, Any
from urllib.parse import urljoin

from ..base import BaseCrawler, BookInfo, ChapterInfo, ChapterContent


# Cookie 存储文件
COOKIE_FILE = Path(__file__).parent.parent.parent / "cookies.json"
# 字体映射缓存目录
FONT_CACHE_DIR = Path(__file__).parent.parent.parent / "font_cache"

# 默认请求头
DEFAULT_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
}


class FanqieCrawler(BaseCrawler):
    """番茄小说爬虫"""

    SOURCE_NAME = "番茄小说"
    DOMAINS = ["fanqienovel.com", "fanqie", "changdun"]

    _cached_font_mapping: Dict[int, str] = {}  # 改为 int key

    def __init__(self):
        super().__init__()
        self.session.headers.update(DEFAULT_HEADERS)
        self._cookie_file = COOKIE_FILE
        self._load_cookies()

    # ---------- Cookie 管理 ----------

    def _load_cookies(self):
        """从文件加载 Cookie"""
        if self._cookie_file.exists():
            try:
                with open(self._cookie_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    cookies = data.get('cookies', {})
                    for name, value in cookies.items():
                        self.session.cookies.set(name, value)
                print(f"[Fanqie] 已加载 {len(cookies)} 个 Cookie")
            except Exception as e:
                print(f"[Fanqie] 加载 Cookie 失败: {e}")

    def _save_cookies(self):
        """保存 Cookie 到文件"""
        try:
            cookies = {}
            for cookie in self.session.cookies:
                cookies[cookie.name] = cookie.value
            with open(self._cookie_file, 'w', encoding='utf-8') as f:
                json.dump({'cookies': cookies, 'saved_at': time.time()}, f, ensure_ascii=False, indent=2)
            print(f"[Fanqie] 已保存 {len(cookies)} 个 Cookie")
        except Exception as e:
            print(f"[Fanqie] 保存 Cookie 失败: {e}")

    def set_cookies_string(self, cookie_string: str):
        """从浏览器复制的 Cookie 字符串设置 Cookie"""
        for item in cookie_string.split(';'):
            item = item.strip()
            if '=' in item:
                name, value = item.split('=', 1)
                self.session.cookies.set(name.strip(), value.strip())
        self._save_cookies()
        print(f"[Fanqie] 已设置 Cookie")

    def clear_cookies(self):
        """清除所有 Cookie"""
        self.session.cookies.clear()
        if self._cookie_file.exists():
            self._cookie_file.unlink()
        print(f"[Fanqie] 已清除 Cookie")

    # ---------- HTTP 工具 ----------

    def _get(self, url: str) -> str:
        """安全的 GET 请求，返回 HTML"""
        max_retries = 3
        for attempt in range(max_retries):
            try:
                response = self.session.get(url, timeout=20, allow_redirects=True)
                response.raise_for_status()
                return response.text
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"[Fanqie] 请求失败 ({attempt+1}/{max_retries}): {e}")
                    time.sleep(1)
                else:
                    raise
        return ""

    def _extract_json_from_html(self, html: str) -> Optional[dict]:
        """从 HTML 中提取内嵌的 JSON 数据"""
        patterns = [
            r'<script[^>]*id="[^"]*_NEXT_DATA__[^"]*"[^>]*>([^<]+)</script>',
            r'<script[^>]*type="application/json"[^>]*>([^<]+)</script>',
            r'window\.__INITIAL_STATE__\s*=\s*(\{[^<]+?\});',
            r'window\.__DATA__\s*=\s*(\{[^<]+?\});',
        ]
        for pat in patterns:
            try:
                match = re.search(pat, html, re.DOTALL)
                if match:
                    return json.loads(match.group(1).strip())
            except (json.JSONDecodeError, Exception):
                continue
        return None

    # ---------- 小说信息 ----------

    def search(self, keyword: str) -> List[BookInfo]:
        return []

    def get_book_info(self, url: str) -> Optional[BookInfo]:
        print(f"[Fanqie] 正在获取小说信息: {url}")
        try:
            html = self._get(url)
            if not html or len(html) < 100:
                return None

            title = self._extract_title(html)
            author = self._extract_author(html)
            description = self._extract_description(html)

            print(f"[Fanqie] 书名: {title}, 作者: {author}")
            if not title:
                return None

            return BookInfo(
                title=title, author=author or "未知作者",
                description=description or "", tags=[],
                source_url=url, source_name=self.SOURCE_NAME
            )
        except Exception as e:
            print(f"[Fanqie] 获取小说信息失败: {e}")
            return None

    def _extract_title(self, html: str) -> str:
        import parsel
        selector = parsel.Selector(html)
        for pat in ['.info-name h1::text', 'h1::text', '.book-name::text']:
            r = selector.css(pat).get()
            if r and r.strip():
                return r.strip()
        match = re.search(r'<meta[^>]*property="og:title"[^>]*content="([^"]+)"', html)
        if match:
            return match.group(1).strip()
        match = re.search(r'<title>([^<\|\-—]+)', html)
        if match:
            return match.group(1).strip()
        return "未知书名"

    def _extract_author(self, html: str) -> str:
        import parsel
        selector = parsel.Selector(html)
        for pat in ['.author-name-text::text', '.book-author::text', '.author::text']:
            r = selector.css(pat).get()
            if r and r.strip():
                return r.strip()
        match = re.search(r'作者[：:\s]+([^\s<>\n]{2,30})', html)
        if match:
            return match.group(1).strip()
        return "未知作者"

    def _extract_description(self, html: str) -> str:
        import parsel
        selector = parsel.Selector(html)
        for pat in ['.book-intro::text', '.info-intro::text', '.intro::text', 'p.intro::text']:
            r = selector.css(pat).get()
            if r and r.strip() and len(r.strip()) > 5:
                return r.strip()
        return ""

    # ---------- 章节列表 ----------

    def get_chapter_list(self, url: str) -> List[ChapterInfo]:
        print(f"[Fanqie] 正在获取章节列表: {url}")
        try:
            html = self._get(url)
            if not html:
                return []

            import parsel
            selector = parsel.Selector(html)

            # 优先用 CSS 选择器提取章节
            chapter_patterns = [
                ('.chapter-item-title::attr(href)', '.chapter-item-title::text'),
                ('a[href*="/reader/"]::attr(href)', 'a[href*="/reader/"]::text'),
                ('a[href*="/page/"]::attr(href)', 'a[href*="/page/"]::text'),
                ('[class*="chapter"] a::attr(href)', '[class*="chapter"] a::text'),
                ('.chapter-list a::attr(href)', '.chapter-list a::text'),
                ('.catalog a::attr(href)', '.catalog a::text'),
            ]

            for href_sel, title_sel in chapter_patterns:
                hrefs = selector.css(href_sel).getall()
                titles = selector.css(title_sel).getall()
                if not hrefs or not titles:
                    continue

                min_len = min(len(hrefs), len(titles))
                if min_len == 0:
                    continue

                chapters = []
                start_idx = 0
                if len(hrefs) > len(titles):
                    start_idx = len(hrefs) - len(titles)

                for i in range(min_len):
                    href = hrefs[start_idx + i]
                    title = titles[i].strip()
                    if not href or not title:
                        continue
                    if any(kw in title for kw in ['更多', '查看', '加载', '继续']):
                        continue
                    if len(title) > 80:
                        continue
                    if not href.startswith('http'):
                        href = urljoin('https://fanqienovel.com', href)
                    chapters.append(ChapterInfo(title=title, url=href, index=len(chapters)))

                if chapters:
                    print(f"[Fanqie] CSS 选择器找到 {len(chapters)} 章")
                    return chapters

            # 兜底：正则匹配
            matches = re.findall(r'<a[^>]*href="([^"]+)"[^>]*>([^<]{2,80}?章[^<]*)</a>', html)
            if matches:
                chapters = []
                seen = set()
                for href, title in matches:
                    title = title.strip()
                    if title in seen or len(title) > 80:
                        continue
                    seen.add(title)
                    if not href.startswith('http'):
                        href = urljoin('https://fanqienovel.com', href)
                    chapters.append(ChapterInfo(title=title, url=href, index=len(chapters)))
                if chapters:
                    print(f"[Fanqie] 正则找到 {len(chapters)} 章")
                    return chapters

            print(f"[Fanqie] 警告: 未找到任何章节，页面大小 {len(html)} 字符")
            return []
        except Exception as e:
            print(f"[Fanqie] 获取章节列表失败: {e}")
            return []

    # ---------- 章节内容与字体解密 ----------

    def get_chapter_content(self, chapter: ChapterInfo) -> Optional[ChapterContent]:
        """获取章节内容，并解密字体加密字符"""
        try:
            html = self._get(chapter.url)
            if not html:
                return None

            import parsel
            selector = parsel.Selector(html)

            # 章节标题
            chapter_title = chapter.title
            for pat in ['.muye-reader-title::text', 'h1::text', '.chapter-title::text']:
                t = selector.css(pat).get()
                if t and t.strip():
                    chapter_title = t.strip()
                    break

            # 正文提取（多种选择器尝试）
            raw_content = ""
            content_patterns = [
                '.muye-reader-content-16 p::text',
                '.muye-reader-content p::text',
                '.chapter-content p::text',
                '.content p::text',
                '.reader-content p::text',
                'article p::text',
            ]
            for pat in content_patterns:
                paragraphs = selector.css(pat).getall()
                if paragraphs and any(len(p.strip()) > 5 for p in paragraphs):
                    raw_content = '\n'.join(p.strip() for p in paragraphs if p.strip())
                    break

            if not raw_content:
                para_matches = re.findall(r'<p[^>]*>([^<]{5,})</p>', html)
                if para_matches:
                    raw_content = '\n'.join(p.strip() for p in para_matches if p.strip())

            if not raw_content:
                print(f"[Fanqie] 警告: 未能提取 {chapter.title} 的内容")
                return None

            # ====== 字体解密核心流程 ======
            decrypted = self._decrypt_chapter_content(html, raw_content)

            return ChapterContent(
                title=chapter_title,
                content=decrypted,
                index=chapter.index
            )

        except Exception as e:
            print(f"[Fanqie] 获取章节内容失败: {chapter.title}, {e}")
            return None

    def _decrypt_chapter_content(self, html: str, raw_text: str) -> str:
        """解密文本：优先动态 OCR，其次静态字典"""
        # 合并缓存映射 + 静态字典
        combined_mapping: Dict[int, str] = dict(FanqieCrawler._cached_font_mapping)

        # 1) 加载静态字典（博客中整理的 word_data）
        static_mapping = self._load_static_mapping()
        if static_mapping:
            for k, v in static_mapping.items():
                try:
                    combined_mapping[int(k)] = v
                except (ValueError, TypeError):
                    continue

        # 2) 从当前页面尝试下载 woff2 字体并 OCR 识别（动态）
        if not FanqieCrawler._cached_font_mapping:
            font_url = self._extract_font_url_from_html(html)
            if font_url:
                print(f"[Fanqie] 找到字体文件，开始下载与 OCR 识别: {font_url[:80]}")
                try:
                    from .font_decoder import download_and_decode
                    FONT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
                    dynamic_mapping = download_and_decode(
                        font_url,
                        session=self.session,
                        cache_dir=str(FONT_CACHE_DIR),
                    )
                    if dynamic_mapping:
                        FanqieCrawler._cached_font_mapping.update(dynamic_mapping)
                        combined_mapping.update(dynamic_mapping)
                        print(f"[Fanqie] 动态识别到 {len(dynamic_mapping)} 个字符映射")
                except Exception as e:
                    print(f"[Fanqie] 动态字体识别失败（不影响，继续用静态字典）: {e}")

        # 3) 应用映射解密文本
        if not combined_mapping:
            return raw_text

        result = []
        replaced_count = 0
        for ch in raw_text:
            code = ord(ch)
            if code > 127 and code in combined_mapping:
                result.append(combined_mapping[code])
                replaced_count += 1
            else:
                result.append(ch)

        if replaced_count > 0:
            print(f"[Fanqie] 字体解密完成，替换 {replaced_count} 个加密字符")

        return ''.join(result)

    def _extract_font_url_from_html(self, html: str) -> Optional[str]:
        """从 HTML 中查找 @font-face 的字体文件 URL"""
        patterns = [
            r'@font-face[^}]*src:\s*url\(["\']?([^"\')]+)["\']?\)[^}]*\}',
            r'src:\s*url\(["\']?([^"\')]+\.woff2?[^"\')]*)["\']?\)',
        ]
        for pat in patterns:
            matches = re.findall(pat, html, re.IGNORECASE)
            for url in matches:
                if 'woff' in url.lower() or 'font' in url.lower() or '.ttf' in url.lower():
                    if url.startswith('//'):
                        return 'https:' + url
                    elif url.startswith('/'):
                        return 'https://fanqienovel.com' + url
                    elif not url.startswith('http'):
                        return 'https://fanqienovel.com/' + url.lstrip('/')
                    else:
                        return url
        return None

    def _load_static_mapping(self) -> Dict[str, str]:
        """加载 decrypt/mapping.json 中的静态字典（博客整理的 word_data）"""
        mapping_path = Path(__file__).parent.parent.parent / "decrypt" / "mapping.json"
        if mapping_path.exists():
            try:
                with open(mapping_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    # ---------- 辅助函数 ----------

    def close(self):
        self._save_cookies()
        self.session.close()
