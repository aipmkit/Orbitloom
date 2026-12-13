<div align="center">

# Orbitloom · 秩序

**在 Obsidian 写下今天，在时间轴上安排它。**

A local-first planner that connects Markdown journals, calendars and project boards.

[快速开始](#start) · [日记联动](#diary) · [使用手册](docs/guide.md) · [开发与维护](CONTRIBUTING.md) · [更新记录](CHANGELOG.md)

</div>

![晴空主题的今日任务，工作、生活和购物三栏与右侧助手](docs/today.png)

## 一天只录一遍

早上在日记里写下 `「10:00–11:00 校对夜间阅读原型」`。同步后打开时间面板，把它拖到下午。下一次同步时，日记里的时间也会更新。任务下面写的思考、会议细节和灵感，依然留在笔记里。

Orbitloom 是一套运行在个人电脑上的中文工作台。**不接 AI 也能用**。任务和操作记录保存在本机 SQLite，浏览器负责展示。截图使用虚构数据，首次启动为空。

| 你现在想做什么 | 去哪里 | 实际用法 |
| --- | --- | --- |
| 看看接下来该做什么 | 今日任务 | 按工作、生活、购物查看，完成后保留卡片和时间 |
| 挪动一场会议 | 时间面板 | 切换日、周、月，拖动整段改时间，拉下沿改时长 |
| 跟进一个版本 | 工作区 | 从需求拆到 PRD、设计、开发、测试，也能按进度看 |
| 准备一次旅行 | 生活区 | 自建项目，自由拆分订票、行李和路线 |
| 记下买给谁、花了多少 | 购物清单 | 按个人、对象、家人、宠物分类，确认购买时填实付 |
| 找到常用文字 | 高频剪贴 | 保存重复使用的片段，取用时直接复制 |

![曜石金主题，展开一个虚构需求查看四阶段任务](docs/project.png)

<a id="start"></a>
## 快速开始

当前提供源码版。已在 Apple Silicon Mac 上验证。准备好 [Node.js](https://nodejs.org/)（建议 22.12+ 或 24）、[Rust 稳定版](https://rustup.rs/) 和 Mac 命令行开发工具。日记同步另需 `/usr/bin/python3`（3.9+）。

1. 点仓库右上角 **Code → Download ZIP**，解压。也可以执行 `git clone https://github.com/keson1521/Orbitloom.git`。
2. 在终端输入 `cd `，保留后面的空格，把解压后的项目文件夹拖进终端，按回车。
3. 在该目录运行下面的命令。首次会联网下载依赖并编译，请保持终端打开。

```sh
sh start.sh
```

看到启动地址后，访问 **[http://127.0.0.1:18862](http://127.0.0.1:18862/fusion?page=0)**。在「今日任务 → 生活」新建「散步」，选今天 19:00，去时间面板找到它。勾选后回到今日任务，刷新一次就能验证记录是否保存。按 `Ctrl+C` 停止，下次从同一目录启动。

> 单机单用户设计。无需注册 Orbitloom 账号。不要把本地端口发布到公网，也不要把真实日记放进代码仓库。

<a id="diary"></a>
## 用 Obsidian 试一次双向同步

从一个空白练习目录开始。先停止服务，在项目根目录运行下列命令。它会在个人目录下新建一个独立练习文件夹，终端打印的路径可以直接在 Obsidian 里打开。

```sh
export ORBITLOOM_DIARY="$(mktemp -d "$HOME/Orbitloom-Demo.XXXXXX")"
echo "$ORBITLOOM_DIARY"
cp 分类关键词模板.md "$ORBITLOOM_DIARY/分类关键词.md"
printf '# %s\n## 下午\n「14:00–14:30 核对原型」\n这段只留在本地笔记。\n「18:30 【购物·宠物】买猫粮」\n' "$(date +%F)" > "$ORBITLOOM_DIARY/今日笔记-工作.md"
sh start.sh
```

<table><tr><td width="48%"><img src="docs/sync.png" alt="本地同步设置与频率选择"></td><td>

**① 导入**　左下角设置 → 本地同步 → 立即同步。首次同步从当天开始，过去的日期跳过。

**② 核对**　时间面板出现两个时段，猫粮进入宠物购物栏，感想不会变成任务。

**③ 回写**　把「核对原型」改到 15:00，再点立即同步，回 Obsidian 查看时间和原文。

**④ 自动化**　确认无误后再开启自动同步。默认间隔一小时，服务运行时生效。

</td></tr></table>

**准备接真实笔记？** 先备份，阅读[目录格式、隔离演示数据和冲突处理](docs/guide.md#obsidian)。同步是双向写入，别拿演示库直接切换真实目录。

## 可选连接

- **AI 与 CLI**　右侧默认本地速记。想让 Codex 或 MausBot 查看今天的任务，可以让它执行 `./target/release/zhixu-cli today`。智能对话需单独启用，草稿确认后才保存。
- **资金管理**　可独立部署 [ezBookkeeping](https://github.com/mayswind/ezbookkeeping)。购物完成默认只记在本机，自动记账需要自行配置可信适配器。详见[接入边界](docs/guide.md#connections)。
- **外观**　晴空、曜石金、松石、深林、暮紫、云霞、午夜蓝、纸墨，以及跟随系统。按 `⌘ K` 快速查找，按 `⌘ ,` 调整字号、密度和动效。

## 项目维护与致谢

[更新记录](CHANGELOG.md) · [贡献指南与路线图](CONTRIBUTING.md) · [报告问题](https://github.com/keson1521/Orbitloom/issues)

| 项目 | 关联 |
| --- | --- |
| [Multica](https://github.com/multica-ai/multica) | 仓库首页的信息组织和项目展示参考 |
| [ezBookkeeping](https://github.com/mayswind/ezbookkeeping) | 独立的自托管记账项目，保留其原有功能和许可证，仓库未打包其程序 |
| [Obsidian](https://obsidian.md/) | 通过本地 Markdown 文件互通，无需安装专用插件 |
| [Lucide](https://lucide.dev/) | 界面图标，附[许可证](web/Lucide-LICENSE) |
| [Vue](https://github.com/vuejs/core) · [Vite](https://github.com/vitejs/vite) · [Axum](https://github.com/tokio-rs/axum) · [rusqlite](https://github.com/rusqlite/rusqlite) | 界面、构建、本机服务与数据存储 |

这是个人维护的独立项目。第三方项目的名称和标识归各自权利人所有。
