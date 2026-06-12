"""
站点检测模块
根据 URL 自动判断使用哪个爬虫源
"""

from typing import Optional, Type, List
from .base import BaseCrawler


# 注册的爬虫源列表（延迟导入避免循环依赖）
_CRAWLER_CLASSES: List[Type[BaseCrawler]] = []


def register_crawler(crawler_class: Type[BaseCrawler]):
    """
    注册爬虫源

    Args:
        crawler_class: 爬虫类
    """
    if crawler_class not in _CRAWLER_CLASSES:
        _CRAWLER_CLASSES.append(crawler_class)


def get_crawler_for_url(url: str) -> Optional[BaseCrawler]:
    """
    根据 URL 获取合适的爬虫实例

    Args:
        url: 目标 URL

    Returns:
        爬虫实例，如果没有匹配的返回 None
    """
    # 延迟导入爬虫源
    _lazy_import_crawlers()

    for crawler_class in _CRAWLER_CLASSES:
        if crawler_class.can_handle(url):
            return crawler_class()

    return None


def get_all_crawlers() -> List[Type[BaseCrawler]]:
    """
    获取所有注册的爬虫类

    Returns:
        爬虫类列表
    """
    _lazy_import_crawlers()
    return _CRAWLER_CLASSES.copy()


def _lazy_import_crawlers():
    """
    延迟导入爬虫源
    避免循环导入问题
    """
    if _CRAWLER_CLASSES:
        return

    # 导入具体爬虫源
    try:
        from .sources.fanqie import FanqieCrawler
        register_crawler(FanqieCrawler)
    except ImportError:
        pass

    try:
        from .sources.generic import GenericCrawler
        register_crawler(GenericCrawler)
    except ImportError:
        pass


def detect_site_type(url: str) -> str:
    """
    检测站点类型

    Args:
        url: 目标 URL

    Returns:
        站点类型名称
    """
    url_lower = url.lower()

    if 'fanqienovel' in url_lower or 'fanqie' in url_lower:
        return "番茄小说"

    return "通用站点"
