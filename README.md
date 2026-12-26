# 探径 · MoleAPI

[官网](https://ca-x.github.io/moleapi-web/) · [English](https://ca-x.github.io/moleapi-web/en/) · [下载](https://github.com/ca-x/moleapi-web/releases)

**探径，让每一次请求都有答案。** 在自己的服务器上调试 API、管理环境和运行测试。只需发送 HTTP 请求时，也可以单独使用轻量桌面客户端。

![探径调试本地 HTTP 接口](public/workbench.webp)

## 如何使用

- **服务端**：按平台下载 `moleapi-server-*`，解压并保留 `runtime`。在终端运行 `./moleapi-server`（Windows：`.\moleapi-server.exe`），用本机浏览器打开终端中的一次性链接，创建管理员。请勿分享初始化链接。默认使用 SQLite，升级前请备份数据与授权目录。
- **桌面客户端**：下载 `moleapi-client-*`。支持独立 HTTP 调试，不需要本机服务端。暂不支持读取旧版桌面 SQLite、工作区同步、脚本或其他协议。请保留原有数据。
- **授权**：免费版 5 个客户端，专业版 50 个，旗舰版 200 个。管理员在 Web 工作台「设置 → 授权与购买」管理名额或导入授权。
- 下载后请用同一版本的 `SHA256SUMS` 核对文件。GitHub 自动生成的 Source code 仅包含官网和发布工具，不是应用安装包。

## 官网开发

Node.js 24、已登录的 GitHub CLI：`npm ci && npm test && npm run build`。运行 `npm run dev` 后预览 `/moleapi-web/`。官网在主分支更新和发布后重新部署，并定期刷新，只展示附件完整的稳定版。Manrope 字体使用 [SIL OFL](public/Manrope-LICENSE.txt)。
