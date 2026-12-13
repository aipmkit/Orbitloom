<div align="center">

# Orbitloom · 秩序

**在 Obsidian 写下今天，在时间轴上安排它。**

A local-first planner that connects Markdown journals, calendars and project boards.

[快速开始](#start) · [主题画廊](#themes) · [日记联动](#diary) · [使用手册](docs/guide.md) · [开发与维护](CONTRIBUTING.md) · [更新记录](CHANGELOG.md)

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

<a id="themes"></a>
## 主题画廊 · 让同一份日程换一种光线

**5 套亮色 · 3 套暗色 · 1 种随系统模式**　下面是同一份「今日任务」的八种外观。点图可放大，看看任务标题、完成标记和侧栏选中状态在不同底色上是否合眼。

<table>
<tr>
<td width="50%"><a href="docs/themes/sky.png"><img src="docs/themes/sky.png" alt="晴空主题下的今日任务"></a><br><strong>晴空</strong> · 浅蓝底，深蓝选中态，白天排日程</td>
<td width="50%"><a href="docs/themes/gold.png"><img src="docs/themes/gold.png" alt="曜石金主题下的今日任务"></a><br><strong>曜石金</strong> · 炭黑底，暖金按钮，突出当前操作</td>
</tr>
<tr>
<td width="50%"><a href="docs/themes/jade.png"><img src="docs/themes/jade.png" alt="松石主题下的今日任务"></a><br><strong>松石</strong> · 薄荷绿底，深绿文字，查看日常清单</td>
<td width="50%"><a href="docs/themes/forest.png"><img src="docs/themes/forest.png" alt="深林主题下的今日任务"></a><br><strong>深林</strong> · 深青底，薄荷绿高亮，晚间复盘</td>
</tr>
<tr>
<td width="50%"><a href="docs/themes/iris.png"><img src="docs/themes/iris.png" alt="暮紫主题下的今日任务"></a><br><strong>暮紫</strong> · 淡紫底，紫色导航，整理灵感与计划</td>
<td width="50%"><a href="docs/themes/midnight.png"><img src="docs/themes/midnight.png" alt="午夜蓝主题下的今日任务"></a><br><strong>午夜蓝</strong> · 藏蓝底，冰蓝高亮，夜间查看进度</td>
</tr>
<tr>
<td width="50%"><a href="docs/themes/coral.png"><img src="docs/themes/coral.png" alt="云霞主题下的今日任务"></a><br><strong>云霞</strong> · 暖白底，珊瑚红点缀，安排周末</td>
<td width="50%"><a href="docs/themes/ink.png"><img src="docs/themes/ink.png" alt="纸墨主题下的今日任务"></a><br><strong>纸墨</strong> · 米白底，石墨色文字，阅读长清单</td>
</tr>
</table>

<table>
<tr>
<td width="44%"><a href="docs/themes/picker.png"><img src="docs/themes/picker.png" alt="设置里的九宫格主题选择器，当前选中晴空"></a></td>
<td width="56%">

**从左下角「设置 → 外观与主题」开始**

点一下预览卡，风景、导航、按钮和任务卡片一起换色。勾选标记显示当前选择。选择「随系统」，界面会跟随设备的明暗模式切换。

**还有 5 个独立的显示选项**

- 长清单想少滚几屏，打开「紧凑排列」，关闭「今日风景」。
- 文字偏小，打开「大号文字」。想少些干扰，可关闭「界面动效」和「显示数量」。

偏好保存在当前浏览器，切换外观不会改变任务和日程。

</td>
</tr>
</table>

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
- **快捷键**　按 `⌘ K` 快速查找，按 `⌘ ,` 调整字号、密度和动效。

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
