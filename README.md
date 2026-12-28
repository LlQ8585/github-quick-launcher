# GitHub 快启

一个只有 8.6 MB 的 Windows 桌面小工具：常用 GitHub 页面一键直达，启动时自动检测到 GitHub 的连通性。

## 为什么做它

在国内网络下 `github.com` 经常时而能通、时而握手超时，表现为白屏或页面“消失”。这个工具让你：

- **一点就开**：10 个常用页面（首页、控制台、新建仓库、通知、Issues、Pull requests、安全与 2FA、邮箱验证、访问令牌、个人设置）一键在默认浏览器打开；
- **心里有数**：启动即并发探测 `github.com`、`api.github.com`、`githubassets.com` 三个域名的延迟，绿色表示正常并给出毫秒数，红色表示不通；
- **随时重测**：切换网络（如手机热点）后点「重新检测」，底部提示会告诉你当前是否适合继续操作。

## 使用

直接运行 `GitHub快启.exe`，无需安装，无任何依赖。点击按钮即可打开对应页面。

## 技术实现

- 纯 Python 标准库 + Win32 API（`ctypes`），**不使用任何 GUI 框架**，单文件窗口、启动快、内存小；
- 通过 `urllib` 探测连通性，自动忽略进程环境变量里的代理，与浏览器使用的系统代理行为保持一致；
- 用 PyInstaller 打包为单文件 exe。

## 从源码构建

```bash
pip install pyinstaller
python gen_icon.py app.ico
pyinstaller --noconfirm --onefile --windowed --name GitHubQuick --icon app.ico src/app.py
```

## 目录结构

```
src/app.py     主程序（窗口、探测、页面列表）
gen_icon.py    生成应用图标（纯 Python 写 PNG-in-ICO）
app.ico        生成的图标
```

想增删快捷入口，改 `src/app.py` 里的 `PAGES` 列表即可。
