"""
爬虫基类
定义所有爬虫源必须实现的接口
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
import requests


@dataclass
class BookInfo:
    """小说基本信息"""
    title: str              # 书名
    author: str             # 作者
    cover_url: str = ""     # 封面图片 URL
    description: str = ""   # 简介
    tags: List[str] = None  # 标签
    source_url: str = ""    # 来源 URL
    source_name: str = ""   # 来源名称

    def __post_init__(self):
        if self.tags is None:
            self.tags = []


@dataclass
class ChapterInfo:
    """章节信息"""
    title: str          # 章节名
    url: str            # 章节 URL
    index: int = 0      # 章节序号


@dataclass
class ChapterContent:
    """章节内容"""
    title: str          # 章节名
    content: str        # 章节正文
    index: int = 0      # 章节序号


class BaseCrawler(ABC):
    """
    爬虫基类
    所有具体的爬虫源都需要继承此类并实现相应方法
    """

    # 爬虫源名称
    SOURCE_NAME: str = "未知来源"

    # 站点域名列表（用于自动检测）
    DOMAINS: List[str] = []

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36'
        })

    @abstractmethod
    def search(self, keyword: str) -> List[BookInfo]:
        """
        搜索小说

        Args:
            keyword: 搜索关键词（书名或作者）

        Returns:
            搜索结果列表
        """
        pass

    @abstractmethod
    def get_book_info(self, url: str) -> Optional[BookInfo]:
        """
        获取小说详情

        Args:
            url: 小说详情页 URL

        Returns:
            小说信息，失败返回 None
        """
        pass

    @abstractmethod
    def get_chapter_list(self, url: str) -> List[ChapterInfo]:
        """
        获取章节列表

        Args:
            url: 小说详情页 URL

        Returns:
            章节列表
        """
        pass

    @abstractmethod
    def get_chapter_content(self, chapter: ChapterInfo) -> Optional[ChapterContent]:
        """
        获取章节内容

        Args:
            chapter: 章节信息

        Returns:
            章节内容，失败返回 None
        """
        pass

    def set_headers(self, headers: Dict[str, str]):
        """设置请求头"""
        self.session.headers.update(headers)

    def set_cookies(self, cookies: Dict[str, str]):
        """设置 Cookies"""
        for name, value in cookies.items():
            self.session.cookies.set(name, value)

    def close(self):
        """关闭会话"""
        self.session.close()

    @classmethod
    def can_handle(cls, url: str) -> bool:
        """
        判断是否能处理该 URL

        Args:
            url: 目标 URL

        Returns:
            是否能处理
        """
        url_lower = url.lower()
        return any(domain in url_lower for domain in cls.DOMAINS)
