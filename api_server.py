"""
番茄小说爬取工具 - HTTP API 服务器
提供 RESTful API 供前端调用
"""

import json
import threading
import uuid
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from pathlib import Path

from crawler.detector import detect_site_type, get_crawler_for_url
from crawler.downloader import NovelDownloader, DownloadProgress


# 全局下载任务状态
download_tasks: dict = {}


class APIHandler(BaseHTTPRequestHandler):
    """HTTP API 处理器"""

    def log_message(self, format, *args):
        """自定义日志格式"""
        print(f"[API] {args[0]}")

    def send_json(self, data: dict, status: int = 200):
        """发送 JSON 响应"""
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def get_json_body(self) -> dict:
        """获取请求体 JSON"""
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length > 0:
            body = self.rfile.read(content_length)
            return json.loads(body.decode('utf-8'))
        return {}

    def do_GET(self):
        """处理 GET 请求"""
        path = urlparse(self.path).path

        if path == '/api/health':
            self.send_json({'status': 'ok', 'message': 'API 服务器运行中'})

        elif path == '/api/site-type':
            # 检测站点类型
            params = parse_qs(urlparse(self.path).query)
            url = params.get('url', [''])[0]
            if url:
                site_type = detect_site_type(url)
                self.send_json({'site_type': site_type, 'url': url})
            else:
                self.send_json({'error': '缺少 url 参数'}, 400)

        elif path == '/api/book':
            # 获取小说信息
            params = parse_qs(urlparse(self.path).query)
            url = params.get('url', [''])[0]
            if url:
                try:
                    crawler = get_crawler_for_url(url)
                    if not crawler:
                        self.send_json({'error': '无法识别的站点'}, 400)
                        return

                    book_info = crawler.get_book_info(url)
                    chapters = crawler.get_chapter_list(url)
                    crawler.close()

                    if book_info:
                        self.send_json({
                            'success': True,
                            'book': {
                                'title': book_info.title,
                                'author': book_info.author,
                                'description': book_info.description,
                                'tags': book_info.tags,
                                'source_name': book_info.source_name,
                                'source_url': book_info.source_url,
                            },
                            'chapters': [
                                {'index': c.index, 'title': c.title, 'url': c.url}
                                for c in chapters
                            ],
                            'total_chapters': len(chapters)
                        })
                    else:
                        self.send_json({'error': '获取小说信息失败'}, 500)

                except Exception as e:
                    self.send_json({'error': str(e)}, 500)
            else:
                self.send_json({'error': '缺少 url 参数'}, 400)

        elif path.startswith('/api/task/'):
            # 获取任务状态
            task_id = path.split('/')[-1]
            if task_id in download_tasks:
                self.send_json(download_tasks[task_id])
            else:
                self.send_json({'error': '任务不存在'}, 404)

        elif path == '/api/settings':
            # 获取设置
            self.send_json({
                'output_dir': str(Path('output').absolute()),
                'default_workers': 5,
                'default_delay': 0.5
            })

        elif path == '/api/cookies':
            # 获取当前 Cookie 状态
            from crawler.sources.fanqie import COOKIE_FILE
            cookie_count = 0
            last_update = None
            if COOKIE_FILE.exists():
                try:
                    import json
                    with open(COOKIE_FILE, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        cookies = data.get('cookies', {})
                        cookie_count = len(cookies)
                        last_update = data.get('saved_at')
                except Exception:
                    pass
            self.send_json({
                'has_cookies': cookie_count > 0,
                'cookie_count': cookie_count,
                'last_update': last_update
            })

        else:
            self.send_json({'error': '未找到接口'}, 404)

    def do_POST(self):
        """处理 POST 请求"""
        path = urlparse(self.path).path

        if path == '/api/cookies/set':
            # 设置 Cookie
            data = self.get_json_body()
            cookie_string = data.get('cookies', '')
            if not cookie_string:
                self.send_json({'success': False, 'error': '缺少 cookies 参数'}, 400)
                return

            from crawler.sources.fanqie import FanqieCrawler
            crawler = FanqieCrawler()
            try:
                crawler.set_cookies_string(cookie_string)
                crawler.close()
                self.send_json({'success': True, 'message': 'Cookie 设置成功'})
            except Exception as e:
                self.send_json({'success': False, 'error': str(e)}, 500)

        elif path == '/api/cookies/clear':
            # 清除 Cookie
            from crawler.sources.fanqie import FanqieCrawler
            crawler = FanqieCrawler()
            try:
                crawler.clear_cookies()
                crawler.close()
                self.send_json({'success': True, 'message': 'Cookie 已清除'})
            except Exception as e:
                self.send_json({'success': False, 'error': str(e)}, 500)

        elif path == '/api/download':
            # 开始下载
            data = self.get_json_body()
            url = data.get('url')
            start_chapter = data.get('start_chapter', 0)
            end_chapter = data.get('end_chapter', -1)
            workers = data.get('workers', 5)
            delay = data.get('delay', 0.5)
            output_dir = data.get('output_dir', 'output')

            if not url:
                self.send_json({'error': '缺少 url 参数'}, 400)
                return

            # 创建任务
            task_id = str(uuid.uuid4())
            download_tasks[task_id] = {
                'id': task_id,
                'status': 'starting',
                'progress': 0,
                'current': 0,
                'total': 0,
                'current_chapter': '',
                'success': 0,
                'failed': 0,
                'result': None,
                'error': None
            }

            # 在后台线程执行下载
            def download_worker():
                try:
                    downloader = NovelDownloader(output_dir)

                    def progress_callback(progress: DownloadProgress):
                        download_tasks[task_id].update({
                            'status': 'downloading',
                            'progress': progress.current / progress.total * 100 if progress.total > 0 else 0,
                            'current': progress.current,
                            'total': progress.total,
                            'current_chapter': progress.chapter_title,
                            'success': progress.success,
                            'failed': progress.failed
                        })

                    result = downloader.download(
                        url=url,
                        start_chapter=start_chapter,
                        end_chapter=end_chapter,
                        max_workers=workers,
                        delay=delay,
                        progress_callback=progress_callback
                    )

                    download_tasks[task_id].update({
                        'status': 'completed' if result else 'failed',
                        'progress': 100,
                        'result': result,
                        'error': None if result else '下载失败'
                    })

                except Exception as e:
                    download_tasks[task_id].update({
                        'status': 'error',
                        'error': str(e)
                    })

            threading.Thread(target=download_worker, daemon=True).start()

            self.send_json({'task_id': task_id, 'status': 'started'})

        elif path == '/api/task/stop':
            # 停止任务
            data = self.get_json_body()
            task_id = data.get('task_id')
            if task_id and task_id in download_tasks:
                # TODO: 实现停止逻辑
                self.send_json({'status': 'stopped'})
            else:
                self.send_json({'error': '任务不存在'}, 404)

        elif path == '/api/check-env':
            # 检查环境
            from env_checker import check_and_install_dependencies
            success, failed = check_and_install_dependencies()
            self.send_json({
                'success': success,
                'failed': failed
            })

        else:
            self.send_json({'error': '未找到接口'}, 404)


class APIServer:
    """API 服务器"""

    def __init__(self, host: str = '127.0.0.1', port: int = 8765):
        self.host = host
        self.port = port
        self.server: HTTPServer = None

    def start(self):
        """启动服务器"""
        self.server = HTTPServer((self.host, self.port), APIHandler)
        print(f"=" * 50)
        print(f"  API 服务器已启动")
        print(f"  地址: http://{self.host}:{self.port}")
        print(f"=" * 50)
        print()
        print("可用接口:")
        print("  GET  /api/health       - 健康检查")
        print("  GET  /api/site-type    - 检测站点类型 (?url=...)")
        print("  GET  /api/book         - 获取小说信息 (?url=...)")
        print("  GET  /api/task/{id}    - 获取任务状态")
        print("  GET  /api/settings     - 获取设置")
        print("  POST /api/download     - 开始下载")
        print("  POST /api/check-env    - 检查环境")
        print()
        print("按 Ctrl+C 停止服务器")
        print()

        try:
            self.server.serve_forever()
        except KeyboardInterrupt:
            print("\n服务器已停止")
            self.stop()

    def stop(self):
        """停止服务器"""
        if self.server:
            self.server.shutdown()
            self.server.server_close()


def run_server(host: str = '127.0.0.1', port: int = 8765):
    """运行服务器"""
    server = APIServer(host, port)
    server.start()


if __name__ == '__main__':
    import sys

    host = '127.0.0.1'
    port = 8765

    if len(sys.argv) > 1:
        port = int(sys.argv[1])

    run_server(host, port)
