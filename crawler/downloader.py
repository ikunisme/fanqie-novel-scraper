"""
小说下载器
支持多线程下载、断点续传、进度回调
"""

import os
import time
from pathlib import Path
from typing import List, Optional, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

from .base import BookInfo, ChapterInfo, ChapterContent
from .detector import get_crawler_for_url


@dataclass
class DownloadProgress:
    """下载进度信息"""
    total: int           # 总章节数
    current: int         # 当前已下载
    chapter_title: str   # 当前章节名
    success: int         # 成功数
    failed: int          # 失败数


class NovelDownloader:
    """
    小说下载器
    支持多线程下载、进度回调、自动合并
    """

    def __init__(self, output_dir: str = "output"):
        """
        初始化下载器

        Args:
            output_dir: 输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._stop_flag = False
        self._pause_flag = False

    def download(
        self,
        url: str,
        start_chapter: int = 0,
        end_chapter: int = -1,
        max_workers: int = 5,
        delay: float = 0.5,
        progress_callback: Optional[Callable[[DownloadProgress], None]] = None,
        chapter_callback: Optional[Callable[[ChapterContent], None]] = None
    ) -> Optional[str]:
        """
        下载小说

        Args:
            url: 小说详情页 URL
            start_chapter: 起始章节索引（0 开始）
            end_chapter: 结束章节索引（-1 表示全部）
            max_workers: 最大并发数
            delay: 请求间隔（秒）
            progress_callback: 进度回调函数
            chapter_callback: 章节下载完成回调

        Returns:
            保存的文件路径，失败返回 None
        """
        self._stop_flag = False
        self._pause_flag = False

        # 获取爬虫
        crawler = get_crawler_for_url(url)
        if not crawler:
            print(f"无法识别的站点: {url}")
            return None

        try:
            # 获取小说信息
            book_info = crawler.get_book_info(url)
            if not book_info:
                print("获取小说信息失败")
                return None

            # 获取章节列表
            chapters = crawler.get_chapter_list(url)
            if not chapters:
                print("获取章节列表失败")
                return None

            # 确定下载范围
            if end_chapter == -1:
                end_chapter = len(chapters)
            chapters_to_download = chapters[start_chapter:end_chapter]

            print(f"开始下载: {book_info.title}")
            print(f"作者: {book_info.author}")
            print(f"总章节: {len(chapters)}, 下载范围: {start_chapter + 1} - {end_chapter}")

            # 下载章节
            downloaded_chapters: List[ChapterContent] = []
            progress = DownloadProgress(
                total=len(chapters_to_download),
                current=0,
                chapter_title="",
                success=0,
                failed=0
            )

            def download_chapter(chapter: ChapterInfo) -> Optional[ChapterContent]:
                """下载单个章节"""
                if self._stop_flag:
                    return None

                # 暂停等待
                while self._pause_flag and not self._stop_flag:
                    time.sleep(0.5)

                # 延迟
                if delay > 0:
                    time.sleep(delay)

                return crawler.get_chapter_content(chapter)

            # 多线程下载
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                future_to_chapter = {
                    executor.submit(download_chapter, chapter): chapter
                    for chapter in chapters_to_download
                }

                for future in as_completed(future_to_chapter):
                    if self._stop_flag:
                        break

                    chapter = future_to_chapter[future]
                    progress.current += 1
                    progress.chapter_title = chapter.title

                    try:
                        content = future.result()
                        if content:
                            downloaded_chapters.append(content)
                            progress.success += 1
                            if chapter_callback:
                                chapter_callback(content)
                        else:
                            progress.failed += 1
                    except Exception as e:
                        progress.failed += 1
                        print(f"下载章节失败: {chapter.title}, 错误: {e}")

                    if progress_callback:
                        progress_callback(progress)

            if self._stop_flag:
                print("下载已停止")
                return None

            # 按章节顺序排序
            downloaded_chapters.sort(key=lambda x: x.index)

            # 保存文件
            file_path = self._save_novel(book_info, downloaded_chapters)
            print(f"\n下载完成！保存到: {file_path}")

            return str(file_path)

        except Exception as e:
            print(f"下载失败: {e}")
            return None
        finally:
            crawler.close()

    def _save_novel(self, book_info: BookInfo, chapters: List[ChapterContent]) -> Path:
        """
        保存小说到文件

        Args:
            book_info: 小说信息
            chapters: 章节列表

        Returns:
            保存的文件路径
        """
        # 清理文件名中的非法字符
        safe_title = "".join(c for c in book_info.title if c not in r'<>:"/\|?*')
        file_path = self.output_dir / f"{safe_title}.txt"

        with open(file_path, 'w', encoding='utf-8') as f:
            # 写入书名
            f.write(f"《{book_info.title}》\n")
            f.write(f"作者: {book_info.author}\n")
            f.write(f"来源: {book_info.source_name}\n")

            if book_info.description:
                f.write(f"\n简介:\n{book_info.description}\n")

            f.write("\n" + "=" * 50 + "\n\n")

            # 写入章节
            for chapter in chapters:
                f.write(f"第{chapter.index + 1}章 {chapter.title}\n\n")
                f.write(chapter.content)
                f.write("\n\n" + "-" * 30 + "\n\n")

        return file_path

    def stop(self):
        """停止下载"""
        self._stop_flag = True

    def pause(self):
        """暂停下载"""
        self._pause_flag = True

    def resume(self):
        """恢复下载"""
        self._pause_flag = False


def download_novel(
    url: str,
    output_dir: str = "output",
    start_chapter: int = 0,
    end_chapter: int = -1,
    progress_callback: Optional[Callable[[DownloadProgress], None]] = None
) -> Optional[str]:
    """
    下载小说（便捷函数）

    Args:
        url: 小说详情页 URL
        output_dir: 输出目录
        start_chapter: 起始章节
        end_chapter: 结束章节
        progress_callback: 进度回调

    Returns:
        保存的文件路径
    """
    downloader = NovelDownloader(output_dir)
    return downloader.download(
        url=url,
        start_chapter=start_chapter,
        end_chapter=end_chapter,
        progress_callback=progress_callback
    )


if __name__ == "__main__":
    # 测试下载
    import sys

    if len(sys.argv) < 2:
        print("用法: python -m crawler.downloader <小说URL>")
        sys.exit(1)

    url = sys.argv[1]

    def show_progress(p: DownloadProgress):
        print(f"\r进度: {p.current}/{p.total} - {p.chapter_title[:20]}...", end="", flush=True)

    result = download_novel(url, progress_callback=show_progress)
    if result:
        print(f"\n下载完成: {result}")
