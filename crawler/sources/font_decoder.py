"""
字体解密模块 - 从 woff2 字体文件中动态提取 Unicode 到汉字的映射
方法：fontTools 读取字体 + PIL 渲染图片 + ddddocr OCR 识别
"""

import io
import os
import json
import tempfile
from pathlib import Path
from typing import Dict, Optional

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont


def _font_to_img(code_point: int, font_path: str, img_size: int = 1024) -> Image.Image:
    """将字体中的某个码点渲染成图片
    :param code_point: Unicode 码点（十进制）
    :param font_path: 字体文件路径
    :param img_size: 图片尺寸
    :return: PIL Image 对象（1位灰度图）
    """
    img = Image.new('1', (img_size, img_size), 255)  # 白色背景
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(font_path, int(img_size * 0.7))
    txt = chr(code_point)
    bbox = draw.textbbox((0, 0), txt, font=font)
    x = bbox[2] - bbox[0]
    y = bbox[3] - bbox[1]
    draw.text(((img_size - x) // 2, (img_size - y) // 7), txt, font=font, fill=0)
    return img


def _identify_font_mapping(font_path: str, max_chars: Optional[int] = None) -> Dict[int, str]:
    """使用 ddddocr 识别字体文件中的所有字形，返回 {码点: 字符} 映射
    :param font_path: 字体文件路径
    :param max_chars: 最大识别字符数（用于限制时间，None 表示全部）
    :return: {code_point: char} 字典
    """
    try:
        import ddddocr
    except ImportError:
        print("[FontDecoder] 警告: ddddocr 未安装，无法动态识别字体")
        return {}

    font = TTFont(font_path)
    cmap = font.getBestCmap()
    if not cmap:
        font.close()
        return {}

    ocr = ddddocr.DdddOcr(beta=True, show_ad=False)
    mapping: Dict[int, str] = {}

    # 过滤掉普通 ASCII，只识别高位字符（番茄小说的加密字符）
    target_codes = [cp for cp in cmap.keys() if cp > 127]

    # 限制识别数量，避免太耗时
    if max_chars is not None:
        target_codes = target_codes[:max_chars]

    total = len(target_codes)
    for idx, code_point in enumerate(target_codes, 1):
        try:
            bytes_io = io.BytesIO()
            pil = _font_to_img(code_point, font_path)
            pil.save(bytes_io, format="PNG")
            word = ocr.classification(bytes_io.getvalue())

            if word:  # 仅保存识别成功的结果
                mapping[code_point] = word

            if idx % 20 == 0 or idx == total:
                print(f"[FontDecoder] 进度: {idx}/{total}, 已识别 {len(mapping)} 个字符")
        except Exception as e:
            continue

    font.close()
    return mapping


def download_and_decode(font_url: str, session=None, cache_dir: Optional[str] = None) -> Dict[int, str]:
    """从 URL 下载字体文件并解密
    :param font_url: woff2/woff 字体文件 URL
    :param session: requests.Session 对象（可选）
    :param cache_dir: 缓存目录，避免重复下载与识别（可选）
    :return: {code_point: char} 字典
    """
    import requests

    # 生成缓存键（基于 URL 的 hash）
    font_hash = font_url.split('/')[-1] or f"font_{abs(hash(font_url))}"
    if cache_dir:
        cache_path = Path(cache_dir) / f"{font_hash}.json"
        if cache_path.exists():
            try:
                with open(cache_path, 'r', encoding='utf-8') as f:
                    cached = json.load(f)
                    # 把 key 从 str 转回 int
                    return {int(k): v for k, v in cached.items()}
            except Exception:
                pass

    # 下载字体
    print(f"[FontDecoder] 正在下载字体: {font_url}")
    try:
        if session:
            response = session.get(font_url, timeout=30, headers={
                'Referer': 'https://fanqienovel.com/',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
        else:
            response = requests.get(font_url, timeout=30, headers={
                'Referer': 'https://fanqienovel.com/',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
        if response.status_code != 200:
            print(f"[FontDecoder] 字体下载失败: HTTP {response.status_code}")
            return {}
        font_bytes = response.content
    except Exception as e:
        print(f"[FontDecoder] 字体下载异常: {e}")
        return {}

    # 保存到临时文件（PIL.ImageFont.truetype 需要文件路径）
    with tempfile.NamedTemporaryFile(delete=False, suffix='.woff2') as tmp:
        tmp.write(font_bytes)
        tmp_path = tmp.name

    try:
        mapping = _identify_font_mapping(tmp_path)
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass

    print(f"[FontDecoder] 共识别 {len(mapping)} 个字符")

    # 写入缓存
    if cache_dir and mapping:
        try:
            Path(cache_dir).mkdir(parents=True, exist_ok=True)
            cache_path = Path(cache_dir) / f"{font_hash}.json"
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump({str(k): v for k, v in mapping.items()}, f, ensure_ascii=False, indent=2)
            print(f"[FontDecoder] 映射已缓存到 {cache_path}")
        except Exception:
            pass

    return mapping


def decode_text(text: str, mapping: Dict[int, str]) -> str:
    """使用映射表解密文本
    :param text: 包含加密字符的原始文本
    :param mapping: {code_point: char} 字典
    :return: 解密后的文本
    """
    if not mapping or not text:
        return text

    result = []
    for char in text:
        code = ord(char)
        if code in mapping:
            result.append(mapping[code])
        else:
            result.append(char)
    return ''.join(result)
