using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using Microsoft.Web.WebView2.Core;

namespace NovelCrawler;

public partial class QrLoginWindow : Window
{
    private bool _webViewInitialized;

    public string? ExtractedCookies { get; private set; }

    public QrLoginWindow()
    {
        InitializeComponent();
        Loaded += OnLoaded;
    }

    private async void OnLoaded(object sender, RoutedEventArgs e)
    {
        await InitializeWebViewAsync();
    }

    private async Task InitializeWebViewAsync()
    {
        if (!Dispatcher.CheckAccess())
        {
            await Dispatcher.InvokeAsync(() => InitializeWebViewAsync());
            return;
        }

        string userDataFolder = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "NovelCrawler", "WebView2Cache");

        try
        {
            Directory.CreateDirectory(userDataFolder);
        }
        catch (Exception ex)
        {
            MessageBox.Show(
                $"无法创建缓存目录: {userDataFolder}\n\n错误: {ex.Message}",
                "浏览器初始化失败", MessageBoxButton.OK, MessageBoxImage.Error);
            return;
        }

        SetLoadingText("正在初始化浏览器组件...");

        // 初始化策略：多种参数组合逐个尝试
        // 添加桌面端 User-Agent 避免被识别为移动端
        string desktopUserAgent = "--user-agent=\"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36\"";
        
        var strategyList = new List<(string Name, CoreWebView2EnvironmentOptions Options)>
        {
            ("标准模式", new CoreWebView2EnvironmentOptions
            {
                Language = "zh-CN",
                AdditionalBrowserArguments = desktopUserAgent + " --disable-features=RendererCodeIntegrity,MsSmartScreen"
            }),
            ("无GPU加速", new CoreWebView2EnvironmentOptions
            {
                Language = "zh-CN",
                AdditionalBrowserArguments = desktopUserAgent + " --disable-gpu --disable-software-rasterizer --disable-features=RendererCodeIntegrity"
            }),
            ("最小模式", new CoreWebView2EnvironmentOptions
            {
                Language = "zh-CN",
                AdditionalBrowserArguments = desktopUserAgent + " --no-sandbox --disable-features=RendererCodeIntegrity,MsSmartScreen"
            }),
        };

        Exception? lastException = null;

        foreach (var strategy in strategyList)
        {
            try
            {
                SetLoadingText($"正在初始化浏览器组件（{strategy.Name}）...");

                var env = await CoreWebView2Environment.CreateAsync(
                    browserExecutableFolder: null,
                    userDataFolder: userDataFolder,
                    options: strategy.Options);

                await WebView.EnsureCoreWebView2Async(env);

                await OnWebViewReady();
                return;
            }
            catch (Exception ex)
            {
                lastException = ex;
            }
        }

        // fallback：不传自定义 Environment
        try
        {
            SetLoadingText("正在初始化浏览器组件（回退模式）...");
            await WebView.EnsureCoreWebView2Async();
            await OnWebViewReady();
            return;
        }
        catch (Exception ex)
        {
            lastException = ex;
        }

        // 全部失败
        ShowErrorDetail(lastException, userDataFolder);
    }

    private async Task OnWebViewReady()
    {
        try
        {
            // 注意：不再自动清除 Cookie。
            // 保留历史登录状态（有利于用户已登录时直接跳过扫码）。
            // 用户如需重新登录，可手动点"🗑 清除登录状态"按钮。

            // 启用基本脚本与弹窗能力（登录二维码通常以弹窗形式出现）
            try
            {
                WebView.CoreWebView2.Settings.IsScriptEnabled = true;
                WebView.CoreWebView2.Settings.AreDefaultContextMenusEnabled = true;
                WebView.CoreWebView2.Settings.AreBrowserAcceleratorKeysEnabled = true;
                WebView.CoreWebView2.Settings.IsStatusBarEnabled = true;
                // 允许弹窗（登录二维码需要弹窗）
                WebView.CoreWebView2.Settings.AreDefaultScriptDialogsEnabled = true;
            }
            catch
            {
                // 忽略 Settings 异常
            }

            // 导航到番茄小说首页，由用户自行点击登录按钮
            // 这样比固定 login URL 更可靠（站点结构可能变化）
            WebView.CoreWebView2.Navigate("https://fanqienovel.com/");

            _webViewInitialized = true;
            LoadingOverlay.Visibility = Visibility.Collapsed;
        }
        catch (Exception ex)
        {
            MessageBox.Show(
                $"浏览器启动后出错: {ex.Message}",
                "错误", MessageBoxButton.OK, MessageBoxImage.Error);
        }

        await Task.CompletedTask;
    }

    private void SetLoadingText(string text)
    {
        if (!Dispatcher.CheckAccess())
        {
            Dispatcher.Invoke(() => SetLoadingText(text));
            return;
        }
        try
        {
            if (LoadingText != null)
            {
                LoadingText.Text = text;
            }
        }
        catch
        {
            // 忽略 UI 更新异常
        }
    }

    private void ShowErrorDetail(Exception? ex, string userDataFolder)
    {
        var sb = new StringBuilder();
        sb.AppendLine("WebView2 浏览器组件初始化失败。");
        sb.AppendLine();

        bool hasRuntime = CheckWebView2RuntimeInstalled();
        sb.AppendLine($"WebView2 运行时检测: {(hasRuntime ? "已安装" : "未安装")}");
        sb.AppendLine($"用户数据目录: {userDataFolder}");
        sb.AppendLine($"当前用户: {Environment.UserName}");
        sb.AppendLine();

        if (!hasRuntime)
        {
            sb.AppendLine("【核心问题】未检测到 WebView2 运行时。");
            sb.AppendLine("请下载安装: https://developer.microsoft.com/microsoft-edge/webview2/");
            sb.AppendLine("（选择 Evergreen Bootstrapper）");
            sb.AppendLine();
        }
        else
        {
            sb.AppendLine("可能原因:");
            sb.AppendLine("1. 运行时版本过旧（请安装最新版）");
            sb.AppendLine("2. 用户数据目录被杀毒软件/组策略限制写入");
            sb.AppendLine("3. Edge 浏览器被企业组策略限制使用");
            sb.AppendLine("4. 请尝试以管理员身份运行本程序");
            sb.AppendLine();
        }

        if (ex != null)
        {
            sb.AppendLine("【详细错误信息】");
            sb.AppendLine($"类型: {ex.GetType().Name}");
            sb.AppendLine($"消息: {ex.Message}");
            if (!string.IsNullOrEmpty(ex.StackTrace))
            {
                var stack = ex.StackTrace?.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries)
                    .FirstOrDefault();
                if (stack != null) sb.AppendLine($"位置: {stack.Trim()}");
            }
        }

        MessageBox.Show(sb.ToString(), "浏览器组件初始化失败",
            MessageBoxButton.OK, MessageBoxImage.Error);
    }

    private static bool CheckWebView2RuntimeInstalled()
    {
        try
        {
            using var key64 = Microsoft.Win32.Registry.LocalMachine
                .OpenSubKey(@"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}");
            if (key64 != null)
            {
                var pv = key64.GetValue("pv") as string;
                if (!string.IsNullOrEmpty(pv) && pv != "0.0.0.0")
                    return true;
            }

            using var keyUser = Microsoft.Win32.Registry.CurrentUser
                .OpenSubKey(@"Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}");
            if (keyUser != null)
            {
                var pv = keyUser.GetValue("pv") as string;
                if (!string.IsNullOrEmpty(pv) && pv != "0.0.0.0")
                    return true;
            }

            string[] possiblePaths =
            {
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
                    "Microsoft", "EdgeWebView2", "Application"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "Microsoft", "EdgeWebView2", "Application"),
            };
            foreach (var p in possiblePaths)
            {
                if (Directory.Exists(p))
                {
                    var exe = Directory.GetFiles(p, "msedgewebview2.exe",
                        SearchOption.AllDirectories).FirstOrDefault();
                    if (exe != null) return true;
                }
            }
            return false;
        }
        catch
        {
            return false;
        }
    }

    // ---------- 导航事件 ----------

    private void WebView_NavigationStarting(object sender, CoreWebView2NavigationStartingEventArgs e)
    {
        if (!_webViewInitialized || CurrentUrlText == null) return;
        CurrentUrlText.Text = "正在跳转: " + e.Uri;
    }

    private void WebView_NavigationCompleted(object sender, CoreWebView2NavigationCompletedEventArgs e)
    {
        if (CurrentUrlText != null && WebView.CoreWebView2 != null)
        {
            CurrentUrlText.Text = WebView.CoreWebView2.Source;
        }

        _ = DetectLoginStatusAsync();
    }

    private async Task DetectLoginStatusAsync()
    {
        if (!_webViewInitialized || WebView.CoreWebView2 == null) return;

        try
        {
            var cookies = await WebView.CoreWebView2.CookieManager.GetCookiesAsync(null);
            var cookieList = cookies.ToList();

            // 只要有任意域的有效 Cookie（长度 > 8），就认为可能已登录
            var validCookies = cookieList
                .Where(c => !string.IsNullOrEmpty(c.Value) && c.Value.Length > 8)
                .ToList();

            if (validCookies.Count >= 2)
            {
                SetLoginStatus(true, $"检测到可能已登录（{validCookies.Count} 个有效 Cookie）");
            }
            else
            {
                SetLoginStatus(false, "未登录，请在上方浏览器中扫码登录");
            }
        }
        catch
        {
            SetLoginStatus(false, "等待登录...");
        }
    }

    private void SetLoginStatus(bool loggedIn, string text)
    {
        Dispatcher.Invoke(() =>
        {
            LoginStatusText.Text = text;
            if (loggedIn)
            {
                LoginStatusDot.Fill = new SolidColorBrush(Color.FromRgb(82, 196, 26));
                LoginStatusText.Foreground = new SolidColorBrush(Color.FromRgb(82, 196, 26));
            }
            else
            {
                LoginStatusDot.Fill = new SolidColorBrush(Color.FromRgb(250, 173, 20));
                LoginStatusText.Foreground = new SolidColorBrush(Color.FromRgb(250, 173, 20));
            }
        });
    }

    // ---------- 按钮事件 ----------

    private async void ReloadButton_Click(object sender, RoutedEventArgs e)
    {
        if (!_webViewInitialized || WebView.CoreWebView2 == null)
        {
            await InitializeWebViewAsync();
            return;
        }
        try
        {
            WebView.CoreWebView2.Reload();
        }
        catch (Exception ex)
        {
            MessageBox.Show($"重新加载失败: {ex.Message}", "错误",
                MessageBoxButton.OK, MessageBoxImage.Error);
        }
    }

    private void ClearLoginButton_Click(object sender, RoutedEventArgs e)
    {
        if (!_webViewInitialized || WebView.CoreWebView2 == null)
        {
            MessageBox.Show("浏览器组件尚未加载完成", "提示",
                MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }

        var result = MessageBox.Show(
            "确认清除当前浏览器的所有登录 Cookie？\n\n清除后需要重新扫码登录。",
            "确认清除登录状态",
            MessageBoxButton.YesNo, MessageBoxImage.Question);

        if (result != MessageBoxResult.Yes) return;

        try
        {
            WebView.CoreWebView2.CookieManager.DeleteAllCookies();
            SetLoginStatus(false, "已清除登录状态，请重新扫码登录");

            // 重新加载当前页面，以便用户看到登录入口
            WebView.CoreWebView2.Navigate("https://fanqienovel.com/");
            MessageBox.Show("已清除登录状态，页面正在刷新", "完成",
                MessageBoxButton.OK, MessageBoxImage.Information);
        }
        catch (Exception ex)
        {
            MessageBox.Show($"清除失败: {ex.Message}", "错误",
                MessageBoxButton.OK, MessageBoxImage.Error);
        }
    }

    private async void ExtractCookieButton_Click(object sender, RoutedEventArgs e)
    {
        if (!_webViewInitialized || WebView.CoreWebView2 == null)
        {
            MessageBox.Show("浏览器组件尚未加载完成，请稍候", "提示",
                MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }

        try
        {
            var cookies = await WebView.CoreWebView2.CookieManager.GetCookiesAsync(null);
            var cookieList = cookies.ToList();

            // 提取所有域的 Cookie：番茄小说、字节 SSO、长短短篇等全部包括
            // 只要 Name 非空且 Value 非空就保留，确保爬虫在服务器端能完整模拟登录态
            var targetCookies = cookieList
                .Where(c => !string.IsNullOrEmpty(c.Name) && !string.IsNullOrEmpty(c.Value))
                .ToList();

            if (!targetCookies.Any())
            {
                MessageBox.Show(
                    "未检测到登录 Cookie。\n\n请先在上方浏览器中完成扫码/账号登录，登录成功后再点此按钮。",
                    "提示", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            // 组装 Cookie 字符串（name=value; 格式），供后端 requests.Session 使用
            var cookieBuilder = new StringBuilder();
            foreach (var cookie in targetCookies)
            {
                cookieBuilder.Append(cookie.Name);
                cookieBuilder.Append('=');
                cookieBuilder.Append(cookie.Value);
                cookieBuilder.Append("; ");
            }

            ExtractedCookies = cookieBuilder.ToString().TrimEnd(' ', ';');
            var validCount = targetCookies.Count;

            var result = MessageBox.Show(
                $"成功提取到 {validCount} 个登录 Cookie。\n\n是否保存并返回主界面？",
                "提取成功", MessageBoxButton.YesNo, MessageBoxImage.Information);

            if (result == MessageBoxResult.Yes)
            {
                DialogResult = true;
                Close();
            }
        }
        catch (Exception ex)
        {
            MessageBox.Show($"提取 Cookie 失败：{ex.Message}", "错误",
                MessageBoxButton.OK, MessageBoxImage.Error);
        }
    }
}
