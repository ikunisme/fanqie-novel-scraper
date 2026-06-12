using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace NovelCrawler;

public partial class MainWindow : Window
{
    private readonly HttpClient _httpClient;
    private CancellationTokenSource? _downloadCts;
    private string? _currentTaskId;
    private string? _loadedUrl;
    private int _totalChapters;

    public MainWindow()
    {
        InitializeComponent();
        _httpClient = new HttpClient { BaseAddress = new Uri("http://127.0.0.1:8765") };
        _httpClient.Timeout = TimeSpan.FromSeconds(30);

        Loaded += async (s, e) =>
        {
            await CheckApiConnectionAsync();
            await CheckCookieStatusAsync();
        };
    }

    private async Task CheckCookieStatusAsync()
    {
        try
        {
            var response = await _httpClient.GetAsync("/api/cookies");
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                var data = JsonNode.Parse(json);
                var hasCookies = data?["has_cookies"]?.GetValue<bool>() ?? false;
                var count = data?["cookie_count"]?.GetValue<int>() ?? 0;

                Dispatcher.Invoke(() =>
                {
                    if (hasCookies)
                    {
                        CookieStatusDot.Fill = new SolidColorBrush(Color.FromRgb(82, 196, 26));
                        CookieStatusText.Text = $"已登录 ({count} 个 Cookie)";
                        CookieStatusText.Foreground = new SolidColorBrush(Color.FromRgb(82, 196, 26));
                    }
                    else
                    {
                        CookieStatusDot.Fill = new SolidColorBrush(Color.FromRgb(255, 152, 0));
                        CookieStatusText.Text = "未登录（番茄小说需要登录）";
                        CookieStatusText.Foreground = new SolidColorBrush(Color.FromRgb(255, 152, 0));
                    }
                });
            }
        }
        catch (Exception)
        {
        }
    }

    private void CookieInput_TextChanged(object sender, TextChangedEventArgs e)
    {
        if (CookieInput != null && SaveCookieButton != null)
        {
            SaveCookieButton.IsEnabled = !string.IsNullOrWhiteSpace(CookieInput.Text);
        }
    }

    private async void SaveCookieButton_Click(object sender, RoutedEventArgs e)
    {
        var cookies = CookieInput.Text?.Trim();
        if (string.IsNullOrWhiteSpace(cookies)) return;

        try
        {
            var requestObj = new { cookies };
            var json = JsonSerializer.Serialize(requestObj);
            var content = new StringContent(json, Encoding.UTF8, "application/json");
            var response = await _httpClient.PostAsync("/api/cookies/set", content);

            if (response.IsSuccessStatusCode)
            {
                Log("登录状态已保存");
                await CheckCookieStatusAsync();
                CookieInput.Text = "";
                MessageBox.Show("登录状态已保存！现在可以加载小说了。", "成功",
                    MessageBoxButton.OK, MessageBoxImage.Information);
            }
            else
            {
                Log("保存登录状态失败");
            }
        }
        catch (Exception ex)
        {
            Log($"保存登录状态出错: {ex.Message}");
        }
    }

    private async void ClearCookieButton_Click(object sender, RoutedEventArgs e)
    {
        var result = MessageBox.Show("确认清除登录状态吗？", "确认",
            MessageBoxButton.YesNo, MessageBoxImage.Question);
        if (result != MessageBoxResult.Yes) return;

        try
        {
            var requestObj = new { };
            var json = JsonSerializer.Serialize(requestObj);
            var content = new StringContent(json, Encoding.UTF8, "application/json");
            var response = await _httpClient.PostAsync("/api/cookies/clear", content);

            if (response.IsSuccessStatusCode)
            {
                Log("登录状态已清除");
                await CheckCookieStatusAsync();
            }
        }
        catch (Exception ex)
        {
            Log($"清除登录状态出错: {ex.Message}");
        }
    }

    private void QrLoginButton_Click(object sender, RoutedEventArgs e)
    {
        try
        {
            Log("正在打开扫码登录窗口...");
            var qrWindow = new QrLoginWindow
            {
                Owner = this
            };

            var dialogResult = qrWindow.ShowDialog();

            if (dialogResult == true && !string.IsNullOrEmpty(qrWindow.ExtractedCookies))
            {
                Log($"成功提取到登录状态");

                // 将 Cookie 发送到后端保存
                var task = Task.Run(async () =>
                {
                    try
                    {
                        var requestObj = new { cookies = qrWindow.ExtractedCookies };
                        var json = JsonSerializer.Serialize(requestObj);
                        var content = new StringContent(json, Encoding.UTF8, "application/json");
                        var response = await _httpClient.PostAsync("/api/cookies/set", content);

                        if (response.IsSuccessStatusCode)
                        {
                            Dispatcher.Invoke(async () =>
                            {
                                await CheckCookieStatusAsync();
                                CookieInput.Text = qrWindow.ExtractedCookies;
                                Log("登录状态已保存到后端");
                                MessageBox.Show("登录成功！现在可以开始下载小说了。", "成功",
                                    MessageBoxButton.OK, MessageBoxImage.Information);
                            });
                        }
                        else
                        {
                            Dispatcher.Invoke(() =>
                            {
                                // 即使后端保存失败，也显示 Cookie 到输入框，让用户可以手动保存
                                CookieInput.Text = qrWindow.ExtractedCookies;
                                SaveCookieButton.IsEnabled = true;
                                Log("后端保存失败，请手动点击 \"保存登录\" 按钮");
                            });
                        }
                    }
                    catch (Exception ex)
                    {
                        Dispatcher.Invoke(() =>
                        {
                            CookieInput.Text = qrWindow.ExtractedCookies;
                            SaveCookieButton.IsEnabled = true;
                            Log($"保存登录状态时出错: {ex.Message}");
                        });
                    }
                });
            }
            else
            {
                Log("扫码登录已取消");
            }
        }
        catch (Exception ex)
        {
            MessageBox.Show($"打开扫码登录窗口失败：{ex.Message}", "错误",
                MessageBoxButton.OK, MessageBoxImage.Error);
        }
    }


    private async Task CheckApiConnectionAsync()
    {
        try
        {
            var response = await _httpClient.GetAsync("/api/health");
            if (response.IsSuccessStatusCode)
            {
                SetStatus(true, "已连接");
                Log("后端服务连接成功");
                Log("请输入小说详情页 URL 开始下载");
            }
            else
            {
                SetStatus(false, "连接失败");
                Log("警告: 无法连接到后端服务");
                Log("请先在项目目录运行: python api_server.py");
            }
        }
        catch (Exception)
        {
            SetStatus(false, "未运行");
            Log("错误: 无法连接到后端服务");
            Log("请先在项目目录运行: python api_server.py");
            Log("然后点击 \"加载小说\" 按钮刷新连接");
        }
    }

    private void SetStatus(bool connected, string text)
    {
        Dispatcher.Invoke(() =>
        {
            StatusDot.Fill = connected
                ? new SolidColorBrush(Color.FromRgb(82, 196, 26))
                : new SolidColorBrush(Color.FromRgb(245, 34, 45));
            StatusText.Text = text;
        });
    }

    private void Log(string message)
    {
        Dispatcher.Invoke(() =>
        {
            var timestamp = DateTime.Now.ToString("HH:mm:ss");
            LogText.Text += $"[{timestamp}] {message}\n";

            var scrollViewer = GetScrollViewer(LogText);
            scrollViewer?.ScrollToEnd();
        });
    }

    private static ScrollViewer? GetScrollViewer(DependencyObject? d)
    {
        if (d == null) return null;
        for (int i = 0; i < VisualTreeHelper.GetChildrenCount(d); i++)
        {
            var child = VisualTreeHelper.GetChild(d, i);
            if (child is ScrollViewer result) return result;
            var fromChild = GetScrollViewer(child);
            if (fromChild != null) return fromChild;
        }
        return null;
    }

    private void LoadButton_Click(object sender, RoutedEventArgs e)
    {
        _ = LoadNovelAsync();
    }

    private async Task LoadNovelAsync()
    {
        var url = UrlInput.Text.Trim();
        if (string.IsNullOrEmpty(url))
        {
            Log("请输入小说地址");
            return;
        }

        Dispatcher.Invoke(() =>
        {
            LoadButton.IsEnabled = false;
            LoadButton.Content = "加载中...";
        });

        Log($"正在加载: {url}");

        try
        {
            var response = await _httpClient.GetAsync($"/api/book?url={Uri.EscapeDataString(url)}");
            var json = await response.Content.ReadAsStringAsync();

            if (!response.IsSuccessStatusCode)
            {
                try
                {
                    var errorObj = JsonNode.Parse(json);
                    Log($"错误: {errorObj?["error"]?.GetValue<string>() ?? "加载失败"}");
                }
                catch
                {
                    Log($"错误: {response.ReasonPhrase}");
                }
                return;
            }

            var data = JsonNode.Parse(json);
            if (data == null)
            {
                Log("错误: 返回数据为空");
                return;
            }

            var book = data["book"];
            var chapters = data["chapters"] as JsonArray;

            var title = book?["title"]?.GetValue<string>() ?? "未知书名";
            var author = book?["author"]?.GetValue<string>() ?? "未知作者";
            var description = book?["description"]?.GetValue<string>() ?? "暂无简介";
            var sourceName = book?["source_name"]?.GetValue<string>() ?? "未知来源";
            _totalChapters = data["total_chapters"]?.GetValue<int>() ?? 0;

            _loadedUrl = url;

            Dispatcher.Invoke(() =>
            {
                BookTitle.Text = title;
                BookAuthor.Text = $"作者: {author}";
                BookDescription.Text = description;
                BookSource.Text = sourceName;
                ChapterCount.Text = $"{_totalChapters} 章";

                BookInfoCard.Visibility = Visibility.Visible;
                DownloadSettingsCard.Visibility = Visibility.Visible;
            });

            Log($"加载成功: {title}");
            Log($"来源: {sourceName}");
            Log($"共 {_totalChapters} 个章节");
            Log("设置好参数后点击 \"开始下载\" 按钮");
        }
        catch (Exception ex)
        {
            Log($"加载失败: {ex.Message}");
            Log("提示: 请确保 python api_server.py 正在运行");
        }
        finally
        {
            Dispatcher.Invoke(() =>
            {
                LoadButton.IsEnabled = true;
                LoadButton.Content = "加载小说";
            });
        }
    }

    private void StartDownloadButton_Click(object sender, RoutedEventArgs e)
    {
        _ = StartDownloadAsync();
    }

    private async Task StartDownloadAsync()
    {
        if (string.IsNullOrEmpty(_loadedUrl))
        {
            Log("请先加载小说");
            return;
        }

        int startChapter, endChapter, workers;

        if (!int.TryParse(StartChapterInput.Text, out startChapter) || startChapter < 1)
        {
            Log("起始章节必须是正整数");
            return;
        }

        if (!int.TryParse(EndChapterInput.Text, out endChapter))
        {
            Log("结束章节必须是整数（-1表示全部）");
            return;
        }

        workers = (int)ConcurrencySlider.Value;

        Dispatcher.Invoke(() =>
        {
            StartDownloadButton.IsEnabled = false;
            StopDownloadButton.IsEnabled = true;
            DownloadProgress.Value = 0;
            ProgressPercent.Text = "0%";
            SuccessCount.Text = "0";
            FailedCount.Text = "0";
        });

        Log($"开始下载: 第 {startChapter} 章" + (endChapter == -1 ? " - 全部" : $" - 第 {endChapter} 章"));
        Log($"并发数: {workers}");

        try
        {
            var requestObj = new
            {
                url = _loadedUrl,
                start_chapter = startChapter - 1,
                end_chapter = endChapter,
                workers,
                delay = 0.5
            };

            var json = JsonSerializer.Serialize(requestObj);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            var response = await _httpClient.PostAsync("/api/download", content);
            var responseJson = await response.Content.ReadAsStringAsync();

            if (!response.IsSuccessStatusCode)
            {
                Log($"错误: {responseJson}");
                return;
            }

            var result = JsonNode.Parse(responseJson);
            _currentTaskId = result?["task_id"]?.GetValue<string>();

            Log($"任务已创建: {_currentTaskId}");

            _downloadCts = new CancellationTokenSource();
            await PollTaskStatusAsync(_downloadCts.Token);
        }
        catch (Exception ex)
        {
            Log($"下载失败: {ex.Message}");
        }
        finally
        {
            Dispatcher.Invoke(() =>
            {
                StartDownloadButton.IsEnabled = true;
                StopDownloadButton.IsEnabled = false;
            });
        }
    }

    private async Task PollTaskStatusAsync(CancellationToken ct)
    {
        var pollStart = DateTime.Now;

        while (!ct.IsCancellationRequested)
        {
            try
            {
                var response = await _httpClient.GetAsync($"/api/task/{_currentTaskId}", ct);
                var json = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    Log("轮询任务状态失败");
                    break;
                }

                var status = JsonNode.Parse(json);
                if (status == null) break;

                var state = status["status"]?.GetValue<string>() ?? "";

                // 更新进度
                var progress = status["progress"]?.GetValue<double>() ?? 0;
                var current = status["current"]?.GetValue<int>() ?? 0;
                var total = status["total"]?.GetValue<int>() ?? 0;
                var currentChapter = status["current_chapter"]?.GetValue<string>() ?? "";
                var success = status["success"]?.GetValue<int>() ?? 0;
                var failed = status["failed"]?.GetValue<int>() ?? 0;

                Dispatcher.Invoke(() =>
                {
                    DownloadProgress.Value = progress;
                    ProgressPercent.Text = $"{progress:F1}%";
                    ProgressText.Text = $"已下载 {current}/{total} | 成功: {success} | 失败: {failed}";
                    CurrentChapterText.Text = string.IsNullOrEmpty(currentChapter) ? "" : $"正在下载: {currentChapter}";
                    SuccessCount.Text = success.ToString();
                    FailedCount.Text = failed.ToString();
                });

                if (state == "completed")
                {
                    var filePath = status["result"]?.GetValue<string>();
                    Log("下载完成！");
                    if (!string.IsNullOrEmpty(filePath))
                    {
                        Log($"保存到: {filePath}");
                    }
                    break;
                }
                else if (state == "failed" || state == "error")
                {
                    var error = status["error"]?.GetValue<string>();
                    Log($"下载失败: {error}");
                    break;
                }

                // 超时保护：超过 30 分钟仍然没有完成则停止轮询
                if ((DateTime.Now - pollStart).TotalMinutes > 30)
                {
                    Log("轮询超时，请手动检查下载结果");
                    break;
                }

                await Task.Delay(500, ct);
            }
            catch (OperationCanceledException)
            {
                Log("下载已停止");
                break;
            }
            catch (Exception ex)
            {
                Log($"轮询出错: {ex.Message}");
                break;
            }
        }

        Dispatcher.Invoke(() =>
        {
            DownloadProgress.Value = 100;
            ProgressPercent.Text = "完成";
        });
    }

    private void StopDownloadButton_Click(object sender, RoutedEventArgs e)
    {
        _downloadCts?.Cancel();
        Log("正在停止下载...");
    }

    private void ConcurrencySlider_ValueChanged(object sender, RoutedPropertyChangedEventArgs<double> e)
    {
        if (ConcurrencyLabel != null)
        {
            ConcurrencyLabel.Text = $"{e.NewValue} 个线程";
        }
    }
}
