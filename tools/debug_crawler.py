"""
番茄小说爬虫 - 诊断工具
测试当前页面结构，帮助调试爬虫

用法:
    cd tools
    python debug_crawler.py <小说URL>
"""

import requests
import re
from pathlib import Path

# 默认请求头
DEFAULT_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
}


def fetch_page(url: str, cookies: dict = None) -> str:
    """获取页面内容"""
    session = requests.Session()
    session.headers.update(DEFAULT_HEADERS)
    if cookies:
        for k, v in cookies.items():
            session.cookies.set(k, v)

    response = session.get(url, timeout=15)
    print(f"HTTP 状态码: {response.status_code}")
    print(f"最终 URL: {response.url}")
    print(f"响应头中的 cookies: {response.cookies.keys()}")

    html = response.text
    print(f"\n页面大小: {len(html)} 字符")

    return html


def analyze_html(html: str):
    """分析页面 HTML 结构，寻找关键元素"""
    print("\n=== 页面分析 ===\n")

    # 1. 查找可能的标题
    print("1. 可能的标题:")
    patterns = [
        r'<h1[^>]*>([^<]+)</h1>',
        r'<meta[^>]*property="og:title"[^>]*content="([^"]+)"',
        r'<title>([^<]+)</title>',
        r'class="[^"]*book-name[^"]*"[^>]*>([^<]+)',
        r'class="[^"]*book-title[^"]*"[^>]*>([^<]+)',
        r'class="[^"]*info-name[^"]*"[^>]*>([^<]+)',
    ]
    for pat in patterns:
        match = re.search(pat, html, re.IGNORECASE)
        if match:
            print(f"  {pat[:60]}... -> {match.group(1).strip()[:50]}")

    # 2. 查找章节链接
    print("\n2. 可能的章节链接:")
    chapter_patterns = [
        r'<a[^>]*href="([^"]+)"[^>]*class="[^"]*chapter[^"]*"[^>]*>([^<]+)</a>',
        r'<a[^>]*href="([^"]+)"[^>]*>([^<]{3,50}?章[^<]*)</a>',
        r'<li[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>([^<]+)</a>',
    ]
    for pat in chapter_patterns:
        matches = re.findall(pat, html, re.IGNORECASE)
        if matches:
            print(f"  {pat[:60]}... -> 找到 {len(matches)} 个")
            for href, title in matches[:5]:
                print(f"    - {title.strip()[:40]} -> {href[:80]}")

    # 3. 查找可能的章节容器 class
    print("\n3. 可能的章节容器 class:")
    classes = set()
    for match in re.finditer(r'class="([^"]+)"', html):
        class_text = match.group(1)
        if any(kw in class_text.lower() for kw in ['chapter', '目录', 'catalog', 'list']):
            if class_text not in classes:
                classes.add(class_text)
                if len(classes) <= 20:
                    print(f"  {class_text[:80]}")

    # 4. 查找内容容器
    print("\n4. 可能的内容容器:")
    content_classes = set()
    for match in re.finditer(r'class="([^"]+)"', html):
        class_text = match.group(1)
        if any(kw in class_text.lower() for kw in ['reader-content', 'content', 'muye', 'text', 'article']):
            if class_text not in content_classes and len(content_classes) < 20:
                content_classes.add(class_text)
                print(f"  {class_text[:80]}")

    # 5. 查找 JSON 数据（番茄小说常用内嵌 JSON）
    print("\n5. 查找内嵌 JSON 数据:")
    json_matches = re.findall(
        r'__NEXT_DATA__[^>]*>([^<]+)</script>',
        html
    )
    if json_matches:
        print(f"  找到 __NEXT_DATA__ (约 {len(json_matches[0])} 字符)")
        Path("debug_next_data.json").write_text(json_matches[0][:2000], encoding='utf-8')
        print(f"  已保存前2000字符到 debug_next_data.json")

    # 6. 查找字体文件 URL
    print("\n6. 查找字体文件:")
    font_patterns = [
        r'url\(["\']?([^"\')]+\.(?:woff2?|ttf|otf))["\']?\)',
        r'<link[^>]*href="([^"]+\.(?:woff2?|ttf|otf))"',
    ]
    for pat in font_patterns:
        matches = re.findall(pat, html, re.IGNORECASE)
        if matches:
            print(f"  找到 {len(matches)} 个字体文件")
            for m in matches[:3]:
                print(f"    - {m[:80]}")

    # 7. 查找加密字符区域
    print("\n7. 查找加密文字区域:")
    paragraphs = re.findall(r'<p[^>]*>([^<]{100,})</p>', html)
    if paragraphs:
        for i, p in enumerate(paragraphs[:3]):
            high_chars = sum(1 for c in p if ord(c) > 127)
            ratio = high_chars / len(p) if len(p) > 0 else 0
            print(f"  段落 {i+1}: {len(p)} 字符, 高位字符比例: {ratio:.2%}")
            print(f"    前60字符: {p[:60]}")


if __name__ == '__main__':
    import sys

    if len(sys.argv) < 2:
        print("用法: python debug_crawler.py <小说URL>")
        print("示例: python debug_crawler.py https://fanqienovel.com/page/1234567890")
        sys.exit(1)

    url = sys.argv[1]
    print(f"正在访问: {url}")
    print("-" * 60)

    try:
        html = fetch_page(url)
        Path("debug_page.html").write_text(html, encoding='utf-8')
        print(f"\n完整 HTML 已保存到 debug_page.html ({len(html)} 字符)")
        analyze_html(html)
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
