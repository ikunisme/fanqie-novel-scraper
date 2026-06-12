"""
通用爬虫
适用于普通静态小说站点（如笔趣阁类）
"""

import re
from typing import List, Optional, Dict
from urllib.parse import urljoin, urlparse
from ..base import BaseCrawler, BookInfo, ChapterInfo, ChapterContent


class GenericCrawler(BaseCrawler):
    """
    通用小说爬虫
    自动适配常见的小说站点结构
    """

    SOURCE_NAME = "通用站点"
    DOMAINS = []  # 空列表表示可以处理任何站点

    # 常见的书名选择器
    TITLE_SELECTORS = [
        'h1::text',
        '.book-name::text',
        '.book-title::text',
        '#info h1::text',
        '.novel-title::text',
        'meta[property="og:title"]::attr(content)',
    ]

    # 常见的作者选择器
    AUTHOR_SELECTORS = [
        '.author::text',
        '.book-author::text',
        '#info p:nth-child(1)::text',
        '.author-name::text',
        'meta[property="og:novel:author"]::attr(content)',
    ]

    # 常见的简介选择器
    INTRO_SELECTORS = [
        '.intro::text',
        '.book-intro::text',
        '#intro::text',
        '.description::text',
        'meta[property="og:description"]::attr(content)',
    ]

    # 常见的章节列表选择器
    CHAPTER_LIST_SELECTORS = [
        '#list dd a',
        '.chapter-list a',
        '.catalog a',
        '#chapters a',
        '.list-chapters a',
        'ul.chapter-list li a',
    ]

    # 常见的章节内容选择器
    CONTENT_SELECTORS = [
        '#content',
        '.chapter-content',
        '.content',
        '#chapter-content',
        '.novel-content',
        'article.content',
    ]

    def __init__(self):
        super().__init__()
        self._base_url = ""
        self._parsed_selectors: Dict[str, str] = {}

    def search(self, keyword: str) -> List[BookInfo]:
        """
        搜索小说

        注意：通用爬虫不支持搜索功能
        用户需要直接输入小说详情页 URL

        Args:
            keyword: 搜索关键词

        Returns:
            空列表
        """
        return []

    def get_book_info(self, url: str) -> Optional[BookInfo]:
        """
        获取小说详情

        Args:
            url: 小说详情页 URL

        Returns:
            小说信息
        """
        try:
            self._base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"

            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            html = response.text

            import parsel
            selector = parsel.Selector(html)

            # 提取书名
            title = self._try_selectors(selector, self.TITLE_SELECTORS)

            # 提取作者
            author = self._try_selectors(selector, self.AUTHOR_SELECTORS)
            if author:
                # 清理作者文本（去除"作者："前缀）
                author = re.sub(r'^(作者|著者|文)[:：\s]*', '', author).strip()

            # 提取简介
            description = self._try_selectors(selector, self.INTRO_SELECTORS)

            # 提取封面
            cover_url = selector.css('.cover img::attr(src)').get()
            if not cover_url:
                cover_url = selector.css('.book-cover img::attr(src)').get()
            if not cover_url:
                cover_url = selector.css('meta[property="og:image"]::attr(content)').get()

            # 处理相对 URL
            if cover_url and not cover_url.startswith('http'):
                cover_url = urljoin(self._base_url, cover_url)

            return BookInfo(
                title=title or "未知书名",
                author=author or "未知作者",
                cover_url=cover_url or "",
                description=description or "",
                tags=[],
                source_url=url,
                source_name=self.SOURCE_NAME
            )

        except Exception as e:
            print(f"获取小说信息失败: {e}")
            return None

    def get_chapter_list(self, url: str) -> List[ChapterInfo]:
        """
        获取章节列表

        Args:
            url: 小说详情页 URL

        Returns:
            章节列表
        """
        try:
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            html = response.text

            import parsel
            selector = parsel.Selector(html)

            # 尝试不同的章节列表选择器
            chapters = []
            for selector_str in self.CHAPTER_LIST_SELECTORS:
                elements = selector.css(selector_str)
                if elements:
                    for i, elem in enumerate(elements):
                        title = elem.css('::text').get()
                        href = elem.css('::attr(href)').get()

                        if title and href:
                            # 处理相对 URL
                            if not href.startswith('http'):
                                href = urljoin(self._base_url, href)

                            chapters.append(ChapterInfo(
                                title=title.strip(),
                                url=href,
                                index=i
                            ))

                    if chapters:
                        break

            return chapters

        except Exception as e:
            print(f"获取章节列表失败: {e}")
            return []

    def get_chapter_content(self, chapter: ChapterInfo) -> Optional[ChapterContent]:
        """
        获取章节内容

        Args:
            chapter: 章节信息

        Returns:
            章节内容
        """
        try:
            response = self.session.get(chapter.url, timeout=15)
            response.raise_for_status()
            html = response.text

            import parsel
            selector = parsel.Selector(html)

            # 提取章节标题
            chapter_title = selector.css('h1::text').get()
            if not chapter_title:
                chapter_title = selector.css('.chapter-title::text').get()
            if not chapter_title:
                chapter_title = chapter.title

            # 尝试不同的内容选择器
            content = ""
            for selector_str in self.CONTENT_SELECTORS:
                content_elem = selector.css(selector_str)
                if content_elem:
                    # 提取所有文本
                    paragraphs = content_elem.css('::text').getall()
                    if paragraphs:
                        content = '\n'.join(p.strip() for p in paragraphs if p.strip())
                        if content:
                            break

            return ChapterContent(
                title=chapter_title.strip() if chapter_title else chapter.title,
                content=content,
                index=chapter.index
            )

        except Exception as e:
            print(f"获取章节内容失败: {e}")
            return None

    def _try_selectors(self, selector, selector_list: List[str]) -> Optional[str]:
        """
        尝试多个选择器，返回第一个匹配的结果

        Args:
            selector: parsel 选择器
            selector_list: 选择器列表

        Returns:
            匹配的文本，未匹配返回 None
        """
        for sel in selector_list:
            result = selector.css(sel).get()
            if result:
                return result.strip()
        return None

    @classmethod
    def can_handle(cls, url: str) -> bool:
        """
        通用爬虫可以处理任何 URL（作为最后的备选）

        Args:
            url: 目标 URL

        Returns:
            始终返回 True
        """
        return True
