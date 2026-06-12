# 番茄小说爬取工具

一款支持番茄小说和通用笔趣阁类站点的小说爬取工具，采用 Python 后端 + C# WPF 前端的混合架构。

## 功能特性

- **自动站点检测**：自动识别番茄小说和普通笔趣阁类站点
- **番茄小说专有**：
  - 内置字体加密解密（静态映射 + ddddocr 动态 OCR 识别）
  - WebView2 扫码登录（支持 Cookie 持久化）
  - 支持付费章节爬取（登录后）
- **通用爬虫**：支持笔趣阁等传统小说站点
- **多线程下载**：并发下载章节，支持暂停/停止
- **美观的 WPF 界面**：现代化 Fluent 风格界面

## 技术栈

| 层级 | 技术 |
|---|---|
| 前端 | C# WPF (.NET 8) / WebView2 |
| 后端 | Python HTTP API Server |
| 爬虫 | requests + parsel |
| 字体解密 | fonttools + pillow + ddddocr |
| 架构 | Python HTTP API (端口 8765) + WPF 前端 |

## 快速开始

### 方式一：直接运行发布版（推荐）

1. 下载 `番茄小说爬取工具-发布版.zip` 并解压
2. 双击 `启动.bat`
3. 开始使用

### 方式二：从源码运行

**环境要求**
- Python 3.8+
- .NET SDK 8.0
- WebView2 Runtime

**启动步骤**

```batch
# 1. 启动 Python 后端
python api_server.py

# 2. 启动 WPF 前端（另开一个终端）
cd src\NovelCrawler
dotnet run
```

**Python 依赖**
```
pip install requests parsel fonttools pillow ddddocr tqdm
```

## 项目结构

```
番茄小说爬取/
├── api_server.py              # Python HTTP API 后端
├── crawler/                   # 爬虫核心模块
│   ├── base.py               # 爬虫基类
│   ├── detector.py           # 站点类型检测
│   ├── downloader.py          # 多线程下载器
│   └── sources/
│       ├── fanqie.py         # 番茄小说爬虫
│       ├── font_decoder.py    # 字体解密
│       └── generic.py        # 通用爬虫
├── decrypt/
│   └── mapping.json           # 字体映射表
├── src/NovelCrawler/         # WPF 前端
│   ├── MainWindow.xaml       # 主界面
│   └── QrLoginWindow.xaml   # 扫码登录窗口
└── tools/
    └── debug_crawler.py      # 调试工具
```

## 使用说明

1. **输入小说 URL**：在主界面输入小说页面 URL
2. **加载书籍信息**：点击「加载」获取书名、作者、章节数
3. **设置下载范围**：可选择从第几章到第几章
4. **开始下载**：点击「开始下载」，支持实时进度显示
5. **扫码登录**：番茄小说付费章节需要登录，点击「📱 扫码登录」

## 番茄小说登录

1. 点击主界面「📱 扫码登录（推荐）」按钮
2. 在 WebView2 浏览器中完成登录（手机扫码或账号密码）
3. 点击「📥 提取登录状态并返回」
4. Cookie 自动保存，后续爬取自动携带登录状态

## 常见问题

| 问题 | 解决方法 |
|---|---|
| 提示 WebView2 未安装 | 下载 [WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/) |
| 下载章节全是乱码 | 首次使用会自动 OCR 识别字体，如仍乱码说明字体映射表需要更新 |
| 章节识别失败 | 可运行 `python tools/debug_crawler.py <URL>` 诊断页面结构 |

## 开源协议

本项目仅供学习交流使用，请勿用于商业用途。
