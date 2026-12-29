# 探径 · MoleAPI

[官网](https://ca-x.github.io/moleapi-web/) · [English](https://ca-x.github.io/moleapi-web/en/) · [下载](https://github.com/ca-x/moleapi-web/releases)

**探径，让每一次请求都有答案。** 在自己的服务器上调试 API、管理环境和运行测试。只需发送 HTTP 请求时，也可以单独使用轻量桌面客户端。

## [操作截图](https://ca-x.github.io/moleapi-web/#preview)

| Web 工作台 | 桌面客户端（Linux） |
| --- | --- |
| [![调试商品列表请求](public/workbench.webp)](public/workbench.webp) | [![打开工作区副本](public/client.webp)](public/client.webp) |
| [提取 JSON 字段](public/fields.webp) · [验证断言](public/checks.webp) | [编辑查询参数](public/params.webp) · [请求鉴权](public/auth.webp) |

从 v0.3.2 起，在 Web 保存 HTTP 请求后，选择「在客户端打开」。`moleapi://` 链接只传服务地址、工作区和请求 ID。桌面端确认并单独登录后打开本地副本，不会自动发送或回写。若未唤起，可复制链接到客户端的「服务」页粘贴。

## 如何使用

- **服务端**：按平台下载 `moleapi-server-*`，解压并保留 `runtime`。在终端运行 `./moleapi-server`（Windows：`.\moleapi-server.exe`），用本机浏览器打开终端中的一次性链接，创建管理员。请勿分享初始化链接。默认使用 SQLite，升级前请备份数据与授权目录。
- **桌面客户端**：下载 `moleapi-client-*`。支持独立 HTTP 调试，不需要本机服务端。暂不支持读取旧版桌面 SQLite、工作区同步、脚本或其他协议。请保留原有数据。
- **授权**：免费版 5 个客户端，专业版 50 个，旗舰版 200 个。管理员在 Web 工作台「设置 → 授权与购买」管理名额或导入授权。
- 下载后请用同一版本的 `SHA256SUMS` 核对文件。GitHub 自动生成的 Source code 仅包含官网和发布工具，不是应用安装包。

## 官网开发

Node.js 24、已登录的 GitHub CLI：`npm ci && npm test && npm run build`。运行 `npm run dev` 后预览 `/moleapi-web/`。官网在主分支更新和发布后重新部署，并定期刷新，只展示附件完整的稳定版。Manrope 字体使用 [SIL OFL](public/Manrope-LICENSE.txt)。

## 国内镜像发布

- 稳定版以 `ghcr.io/ca-x/moleapi:X.Y.Z` 为准。发布完成后将同一摘要的完整镜像（linux/amd64 linux/arm64）同步至 `docker.cnb.cool/dot-me/ca-x/moleapi:X.Y.Z`，不修改 `latest`。同版摘要冲突或权限错误直接停止。
- 在 GitHub 组织允许本仓库读取 Actions secret `CNB_TOKEN`，仅授予指定 CNB 仓库镜像读写权限，并允许公开匿名拉取。同步不依赖私有源码凭据。上传后先匿名核对摘要、架构并实际拉取，再刷新 Pages；官网构建还会重新核对，不通过则隐藏国内地址。
- 失败时无需重发二进制，在 main 上重新运行 `gh workflow run cnb.yml -R ca-x/moleapi-web --ref main -f version=0.3.3`（替换为已发布的目标版本）。本地匿名检查：`bash .github/ci/cnb.sh verify 0.3.3`。仅在 Linux amd64 使用已固定校验值的 regctl。
发现旧版本未提供 GHCR 时，先运行 `gh workflow run docker.yml -R ca-x/moleapi-web --ref main -f version=0.3.3`，使用已发布且校验通过的两份 Linux 包构建。
