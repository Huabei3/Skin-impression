# 🐱 WeWe RSS 保姆级部署教程（Windows）

本教程分三步：安装 WSL2 → 安装 Docker Desktop → 部署 WeWe RSS

---

## 第一步：安装 WSL2

> WSL2 是 Docker Desktop 在 Windows 上的底层虚拟化基础，必须先装。

### 1.1 启用 WSL 功能

以**管理员身份**打开 PowerShell，执行：

```powershell
dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart
```

### 1.2 启用虚拟机平台

```powershell
dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
```

### 1.3 重启电脑

上述命令执行完毕后，**重启电脑**。

### 1.4 下载并安装 WSL2 内核更新包

重启后，用浏览器打开：

```
https://aka.ms/wsl2kernel
```

下载并安装 `wsl_update_x64.msi`（双击一路下一步即可）。

### 1.5 设置 WSL2 为默认版本

管理员 PowerShell 执行：

```powershell
wsl --set-default-version 2
```

### 1.6 安装一个 Linux 发行版

```powershell
wsl --install -d Ubuntu-22.04
```

安装后会提示你创建一个 **Linux 用户名和密码**（比如用户 `kenzie`，密码自己设，别忘记）。

### 1.7 验证 WSL2 安装成功

```powershell
wsl --list --verbose
```

应该看到 `Ubuntu-22.04` 且 VERSION 列显示 `2`。

---

## 第二步：安装 Docker Desktop

### 2.1 下载 Docker Desktop

打开浏览器，访问：

```
https://www.docker.com/products/docker-desktop/
```

点击 **Download for Windows**，下载 `Docker Desktop Installer.exe`。

### 2.2 安装

- 双击安装程序
- 安装过程中确保勾选 **Use WSL 2 instead of Hyper-V**
- 一路下一步，完成后**重启电脑**

### 2.3 验证 Docker 安装成功

重启后打开 PowerShell（普通用户即可），执行：

```powershell
docker --version
```

如果输出类似 `Docker version 27.x.x`，就成功了。

### 2.4 启动 Docker Desktop

- Windows 开始菜单搜索 **Docker Desktop**，打开它
- 等待左下角变绿（显示 `Engine running`）
- PowerShell 再跑一下验证：

```powershell
docker run hello-world
```

看到 `Hello from Docker!` 就算彻底装好。

---

## 第三步：部署 WeWe RSS

### 3.1 了解 WeWe RSS

WeWe RSS 是一个开源工具，通过微信读书账号获取关注的公众号，生成标准 RSS 订阅源。

> 项目地址：https://github.com/cooderl/wewe-rss
> 
> **你需要一个微信读书账号**（正式号，非内测号），用于登录授权。

### 3.2 创建部署目录

```powershell
mkdir D:\WeWeRSS
cd D:\WeWeRSS
```

### 3.3 拉取并启动容器

在 PowerShell 中执行以下命令（一步到位启动，用国内镜像加速）：

```powershell
docker run -d `
  --name wewe-rss `
  -p 4000:4000 `
  -e DATABASE_URL="file:./data/wewe-rss.db" `
  -e AUTH_CODE="" `
  -v D:\WeWeRSS\data:/app/data `
  --restart unless-stopped `
  cooderl/wewe-rss-sqlite:latest
```

> 参数说明：
> - `-p 4000:4000`：把容器的 4000 端口映射到你的本机 4000 端口
> - `AUTH_CODE=""`：暂时不设访问密码，可以先设空，以后改
> - `-v D:\WeWeRSS\data:/app/data`：配置文件和数据持久化到你本机 D 盘
> - `--restart unless-stopped`：电脑重启后自动启动

> ⚠️ 如果 `cooderl/wewe-rss-sqlite:latest` 拉不下来，换国内镜像：
> ```powershell
> docker pull dockerhub.icu/cooderl/wewe-rss-sqlite:latest
> docker tag dockerhub.icu/cooderl/wewe-rss-sqlite:latest cooderl/wewe-rss-sqlite:latest
> ```
> 然后再执行上面的 `docker run` 命令。

### 3.4 确认容器运行

```powershell
docker ps
```

应该看到 `wewe-rss` 容器状态为 `Up`。

### 3.5 打开管理界面

浏览器打开：

```
http://localhost:4000
```

### 3.6 登录微信读书账号

1. 在页面上点击 **扫码登录**，用微信扫码授权
2. 登录成功后，系统会自动读取你微信读书中关注的所有公众号
3. 登录完成后你会在界面看到账号信息和公众号列表

### 3.7 获取 RSS 地址

在管理界面中找到「账号管理」→ 选择你的账号 →「获取RSS」，你会看到类似：

```
http://localhost:4000/feeds/xxxxxxxx.rss
```

这个就是你的公众号聚合 RSS 地址。

### 3.8 （可选）给单个公众号生成 RSS

如果你只想要某个特定公众号（比如某个科技/学术类公众号），在公众号列表中找到它，复制它的专属 RSS 链接即可。

---

## 第四步：让 CodeBuddy 自动抓取新文章

有了 RSS 地址后，你可以：

### 4.1 手动喂给我

把 RSS 链接发给我，我会：
- 解析 RSS 中所有文章标题和链接
- 批量 `web_fetch` 抓取每篇文章内容
- 把非敏感的技术/学术文章整理成 `.md` 保存到本地

### 4.2 定时自动化（后续）

等我确认 RSS 抓取流程稳定后，可以设一个 automation，每天早上自动：
1. 拉取 RSS → 检查有没有新文章
2. 对新文章抓取正文 → 保存为 `.md` 到你指定目录

---

## 常见问题

| 问题 | 解决 |
|------|------|
| Docker 拉取镜像太慢 | 换 Docker 镜像加速器：Docker Desktop → Settings → Docker Engine → 加 `"registry-mirrors": ["https://dockerhub.icu"]` |
| 微信读书扫码登录失败 | 确认账号不是内测版/黑号，可尝试网页版微信读书先登录一次 |
| 容器启动后访问不了 4000 | 检查 `docker ps` 确认容器在运行，检查防火墙是否拦截 |
| 公众号文章 RSS 没内容 | WeWe RSS 利用微信读书抓取，部分公众号可能被微信读书屏蔽/限制 |

---

部署完成后告诉我，我帮你做下一步：验证 RSS 抓取流程 🐱
