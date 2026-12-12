# MCLite

一个玩具级但**能真的玩起来**的 Minecraft 启动器。

- 纯 Python 标准库实现（`tkinter` 做界面，`urllib` 下载，`zipfile` 解压）
- 支持 Java 8 / 17 / 21 自动识别与挑选（Forge 1.12 必须 Java 8，1.20+ 必须 Java 17+，选错了游戏会直接黑屏退出）
- 支持离线登录（想玩单人 / 私服加白名单就够了）
- 支持原版 / Forge / Fabric / Quilt 等加载器
- 支持 BMCLAPI 国内镜像（国内下载快 10 倍）
- 多线程下载 + 断点重试 + 哈希校验 + 跳过已存在文件
- 扫描并复用你已经装好的游戏本体（不用重新下载几百 MB）
- 内置 **Modrinth 模组下载**：按当前版本自动筛选，下载完直接进 `mods` 文件夹
- 界面**中文 / English 一键切换**

> 与 Mojang、Microsoft 没有任何关系。请购买正版 Minecraft 支持开发者。

---

## 快速开始

### 你需要

| 东西 | 说明 |
| --- | --- |
| Windows 10/11 | 只在 Windows 上认真测试过 |
| Python 3.8 以上 | 推荐 3.10 / 3.11。去 [python.org](https://www.python.org/downloads/) 下载时**勾上 Add Python to PATH** |
| 至少一个 Java | 机器上有 Java 8、17、21 中的任意一个都行；启动器会帮你挑对的那个 |

完全不用 pip install 任何东西。

### 三步启动

```batch
git clone https://github.com/你的用户名/mclite.git
cd mclite
启动MCLite.bat
```

或者直接下载源码 zip，解压后双击 `启动MCLite.bat`。

### 使用

1. 左边选一个已安装版本（没有就点右上角 **安装新版本**）
2. 中间填个离线用户名（随便起，别人进你单人世界看到的就是这个名字）
3. 点大大的 **启 动 游 戏**

第一次启动某个版本会自动下载客户端 jar、依赖库和贴图资源，之后每次启动都是秒开。

### 装新版本

右上角 **安装新版本** → 搜索/选择版本 → 点 **安装所选版本**。原版直接装；Forge/Fabric 需要你先去对应网站装加载器，装好之后这个启动器就能识别并启动。

### 装模组

先在左侧选中一个 **Forge / Fabric 版本**（原版没有 `mods` 目录，装不了模组），然后点右上角 **模组下载**：

- 搜索框留空 = 直接列出该版本最热门的模组
- 列表里的游戏版本和加载器是**自动取你当前选中版本**的，不用手填
- 选中一个 → **安装所选模组**（双击也行），文件直接下到 `游戏目录\mods`
- **打开 mods 文件夹** 可以看装了哪些、手动删掉不想要的

模组来自 [Modrinth](https://modrinth.com)，公开接口，不需要注册 API key。

### 换语言

**设置 → 语言**，选 `中文` 或 `English`，保存后界面立刻变成所选语言（下次打开也记得）。

### 设置

右上角 **设置**：

| 项 | 说明 |
| --- | --- |
| 语言 | 中文 / English，保存即生效 |
| 游戏目录 | `.minecraft` 在哪，默认自动扫描 |
| 下载源 | `official` 官方 / `bmclapi` 国内镜像 |
| 下载线程 | 网络差就调小（默认 8） |
| 强制 Java | 留空 = 自动挑；想锁死某个 Java 就填它的 `java.exe` |

---

## 目录结构

```
mc-launcher/
├── main.py                 # 程序入口
├── 启动MCLite.bat          # 双击运行（Windows）
├── dev.bat                 # 调试用（崩了不自动关窗口）
├── launcher/
│   ├── __init__.py
│   ├── config.py           # 配置读写 + 自动探测游戏目录
│   ├── java.py             # 扫描本机 Java + 按版本需求挑一个
│   ├── net.py              # 下载器（多线程 / 重试 / 跳过已存在 / 哈希校验）
│   ├── version.py          # 版本 json 读取、inheritsFrom 合并、规则判断
│   ├── install.py          # 客户端 jar / 依赖库 / 资源 / natives 补齐
│   ├── launch.py            # 拼 Java 命令行 + 离线登录 + 拉起进程
│   ├── mods.py             # Modrinth 搜模组 + 下载到 mods 文件夹
│   ├── i18n.py             # 界面中英文对照表
│   └── ui.py               # tkinter 主界面（5 个窗口）
├── README.md
├── LICENSE                 # MIT
└── .gitignore
```

用户配置、日志、崩溃记录会写到 `%APPDATA%\MCLite\` 下，不会弄脏项目目录。

---

## 常见问题

**Q: 提示"没找到 Java"？**

A: 装一个就行。推荐 [Adoptium](https://adoptium.net/)（以前叫 AdoptOpenJDK），或者 Oracle JDK。Forge 1.12 / 1.16 需要 Java 8，1.17+ 需要 Java 17 以上，1.21+ 推荐 Java 21。

**Q: 启动后黑屏 / 立即退出？**

A: 90% 是 Java 版本不对。在界面底部状态栏看"将使用 Java X"，如果和上面表格里该版本"需要 Java"对不上，就去设置里强制指定一个。

**Q: 离线登录能进正版服务器吗？**

A: 不能。离线模式下 `accessToken` 是 0，正版服务器会踢你。进正版需要微软登录（这个启动器暂时不做，登录过程很容易卡在中间态）。单人 / 开了离线模式的服务器都没问题。

**Q: 下载速度慢？**

A: 设置里把下载源切到 `bmclapi`，国内下载能快很多。

**Q: 想加个 Forge 版本？**

A: 启动器只管原版 + 已经装好的加载器。装 Forge/Fabric 请去他们各自的下载页跑安装程序，装完之后启动器会自动识别。

**Q: 模组下了但游戏里没生效？**

A: 三个常见原因：① 你在原版（没有装 Forge/Fabric）上装的模组；② 模组要求的游戏版本和你选的不一样（下载窗口右上角有显示当前目标版本）；③ Forge 和 Fabric 的模组不能混用。装完记得重启游戏。

**Q: 崩了？**

A: 日志在 `%APPDATA%\MCLite\logs\game-<版本>-<时间>.log`，崩溃截图在游戏目录下的 `crash-reports` 文件夹。

---

## 代码里几个值得单独说的决定

- **为什么用 Python 标准库而不是 Electron / JavaFX？**  
  启动器就是几 MB 的东西，不值得拉一个 100MB+ 的运行时。而且标准库意味着下载下来就能跑，用户环境干净。

- **为什么没有"自动装 Forge"？**  
  Forge 安装器是个带 GUI 的 Java 程序，要你选原版版本点几下才能跑。自动装起来很折腾，出错了也难排查，不如让用户自己跑 Forge 安装器——启动器只负责"让装好的东西跑起来"。

- **为什么 Forge 1.12 那两个 json 没有 `arguments` 字段？**  
  那是 PCL 启动器留下的"合并版"json（inheritsFrom 展开了）。MCLite 已经处理了两种格式：新格式读 `arguments.jvm` / `arguments.game`，老格式补 `-cp`、`-Djava.library.path` 这些。

- **为什么沙箱里启动 1.20.1 会崩？**  
  Forge 启动时要创建 `mods`、`logs` 等目录，如果运行环境禁止写入游戏根目录，就会在 FMLPaths 那一层崩。MCLite 已经在启动前预创建了这些目录，但沙箱仍然拦着——这是沙箱的权限问题，不是启动器的 bug。用户本地运行不会遇到。

## 路线图（可能做，也可能永远不做）

- [ ] 微软正版登录（很想做但容易卡，先看反馈）
- [ ] Forge / Fabric / Quilt 一键安装
- [x] 模组下载（Modrinth，已支持按版本筛选）
- [ ] 资源包 / 光影下载
- [ ] 版本隔离（每个版本独立的 mods / saves 目录）
- [ ] 更多主题（目前只有浅色）
