# Excel 批量数据统计工具（桌面应用平台）

基于 PySide6 的 Windows 桌面应用，采用「统一主窗口 + 可扩展功能模块」的多模块框架。当前内置两个模块：

- **凭证附件批量处理工具**：批量读取源目录中的 Excel 单据，按单据类型提取并统计指定字段，再填入模板的对应工作表，为每个源文件生成一个统计后的 Excel 文件；
- **环境信息**（Demo）：只读展示操作系统、Python、Qt 版本与处理器架构，用于验证独立模块接入。

当前版本号由 `config/app_channel.json` 的 `version` 字段决定（默认 `1.1`），主窗口标题与右上角版本号统一读取该配置。

---

## 功能特性

### 平台特性

- **多模块框架**：主窗口提供左侧模块导航、可折叠/展开的侧边栏与模块内容栈，每个功能模块独立目录、独立加载。
- **应用级自动更新**：右上角「检查更新」按钮 + 启动后约 0.5 秒静默检查；支持 **GitHub / Gitee 双渠道**，版本号与仓库地址均由 `config/app_channel.json` 参数化配置；下载新版 EXE 后由批处理完成备份、替换、失败回滚与重启。
- **统一配置保存**：主窗口关闭或执行更新前，自动调用各模块的 `save_config()` 保存配置。
- **任务占用保护**：任一模块有后台任务运行时（`is_update_busy()`），禁止检查更新与替换 EXE，避免处理中断。
- **可打包**：支持 PyInstaller 打包为单文件 exe，资源与渠道配置内置，业务配置外置于 exe 同级目录。

### 凭证附件批量处理模块

- **批量处理**：一次选择源目录，处理其中任意数量的 `.xlsx` 文件。
- **按单据自动匹配**：从文件名提取单据名，自动套用对应的统计字段配置。
- **分组汇总**：按单据类型对关键列分组求和，自动剔除“小计 / 合计”行并追加“合计”行。
- **模板化输出**：按单据名定位模板中的工作表，只保留该表并填入统计数据。
- **输出目录自动生成**：无需手动选择输出目录，结果固定输出到 `<源目录>/已生成`，目录不存在时自动创建。
- **字段配置界面**：
  - 文件下拉框支持关键字搜索；
  - 统计字段用 `|` 分隔，可保存、恢复默认；
  - 表格展示全部文件配置，支持全选/全不选、批量删除、定位未匹配文件、点击行切换文件；
- **完整性校验**：源目录、模板、字段配置任一不满足时，“开始处理”按钮保持禁用并显示原因。
- **后台线程处理**：Excel 处理在 `QThread` 中执行，界面不卡顿；实时回传日志、进度、成功/失败数量。

---

## 目录结构

```text
ExcelDataTool/
├─ main.py                         程序唯一入口（QApplication、图标、主窗口）
├─ app/                            应用外壳（全局，与具体业务无关）
│  ├─ main_window.py               统一主窗口：侧边栏导航、模块容器、顶部检查更新/版本号
│  └─ update_dialog.py             更新弹窗 UpdateDialog 与更新流程控制器 UpdateController
├─ core/                           应用公共基础能力
│  ├─ version.py                   读取渠道与版本配置、版本比较、发布命名
│  ├─ updater.py                   检查更新/下载更新线程、批处理替换与回滚、退出重启
│  └─ update_providers/            Release 渠道适配
│     ├─ __init__.py               create_provider 工厂
│     ├─ base.py                   Release JSON 解析、附件查找等公共逻辑
│     ├─ github.py                 GitHub Releases 渠道
│     └─ gitee.py                  Gitee Releases 渠道
├─ modules/                        独立功能模块
│  ├─ excel_data_tool/             凭证附件批量处理模块
│  │  ├─ module.py                 模块适配入口
│  │  ├─ ui/main_window.py         模块界面与交互
│  │  └─ core/
│  │     ├─ process_worker.py      Excel 后台处理线程与业务逻辑
│  │     └─ excel_writer.py        Excel 模板写入（纯 openpyxl/pandas，不依赖 Qt）
│  └─ demo_info/                   环境信息 Demo 模块
│     └─ module.py                 只读环境信息页面
├─ assets/                         图标资源（app.ico、app.png、icon_upgrade.svg）
├─ config/                         运行配置（默认不纳入版本管理，app_channel.json 除外）
├─ requirements.txt
├─ ExcelDataTool.spec              PyInstaller 打包配置
├─ build/                          构建中间产物（不提交）
└─ dist/                           打包产物（不提交）
```

---

## 模块化架构

- 主程序 `app/main_window.py` 只负责统一窗口、导航、模块加载和全局更新入口，不承载具体业务逻辑。
- `modules/excel_data_tool/` 独立承载凭证处理功能的界面、后台处理、Excel 写入；`modules/demo_info/` 为只读环境信息示例模块。
- 原 `ui/`、`core/process_worker.py`、`core/excel_writer.py` 等旧兼容路径已移除，业务代码统一位于 `modules/excel_data_tool/` 下。
- `core/` 仅保留应用级公共能力（版本、更新渠道、更新器），供主窗口和所有模块共享。
- 新功能应在 `modules/` 下建立独立目录，通过模块入口接入主窗口，不应直接把业务代码堆进主窗口。

### 模块接入约定

每个模块提供一个模块类（如 `modules/excel_data_tool/module.py` 中的 `ExcelDataToolModule`）：

| 成员 | 是否必需 | 说明 |
|---|---|---|
| `module_id` | 是 | 模块唯一标识 |
| `display_name` | 是 | 显示在左侧导航与页面标题的名称 |
| `create_widget(parent=None)` | 是 | 创建并返回模块页面控件，由主窗口 `QStackedWidget` 接管 |
| `on_close()` | 否 | 主窗口关闭时的回调 |
| 页面控件的 `save_config()` | 否 | 主窗口关闭或应用更新前自动调用，用于保存模块配置 |
| 页面控件的 `is_update_busy()` | 否 | 返回 `True` 时禁止检查/应用更新 |

新模块需在 `app/main_window.py` 的 `_load_initial_modules()` 中注册，例如：

```python
module_classes = [
    ExcelDataToolModule,
    DemoInfoModule,
]
```

侧边栏展开/收起状态通过 `QSettings` 持久化（键 `ui/sidebar_expanded`），不写入 `config/` 下的 JSON。

---

## 环境要求

- Windows 10 / 11，64 位；
- Python 3.11 及以上，64 位（当前验证环境为 Python 3.14.7）；
- 运行依赖：PySide6、pandas、openpyxl、certifi（更新检查的 HTTPS 根证书）；
- 打包另需 PyInstaller。

版本对应关系以 `requirements.txt` 中的已验证版本为准。

---

## 安装与运行

```powershell
# 1. 进入项目根目录
cd ExcelDataTool

# 2. 安装依赖（建议先创建并激活虚拟环境）
pip install -r requirements.txt

# 3. 启动程序
python main.py
```

---

## 使用流程（凭证附件批量处理模块）

1. 启动程序后，在左侧导航选择「凭证附件批量处理工具」。
2. **选择源文件目录**：选择包含 `.xlsx` 文件的文件夹，程序会列出其中所有非临时文件（自动忽略 `~$` 开头的 Excel 临时文件）。
3. **选择输出模板**：选择一个 `.xlsx` 模板文件。模板中必须包含与单据名同名的工作表（如 `销售出库单`）。
4. **配置字段**：
   - 在“选择文件”下拉框中搜索并选中一个源文件；
   - 在“统计字段”中输入该单据需要统计的列名，多列用 `|` 分隔，例如 `供应商|物料名称|单位|实退数量`；
   - 点击“保存当前配置”；字段映射按下方的“单据名”保存，同一单据名的多个文件共用一份配置；
   - “恢复默认字段”用于恢复该单据的 `default_mapping.json` 默认配置；“删除选中配置”可勾选后批量删除；
   - 表格中黄色行表示尚未配置统计字段，可点击“定位未匹配 ▼”逐个查看；
   - 点击表格行可切换到对应文件。
5. **勾选待处理文件**：在“全部文件配置”表格中勾选要处理的文件（“全选”为全选/全不选切换）。
6. **开始处理**：点击“▶ 开始处理”，右侧实时显示日志、进度和成功/失败统计。
   - 输出目录固定为 `<源目录>/已生成`，处理开始时自动创建，无需手动选择；
   - 默认勾选“处理完成后自动打开输出目录”，可在左下角取消。

### 开始按钮的启用条件

以下条件全部满足时才允许开始处理：

- 源目录已选择且目录存在；
- 源目录中至少有一个 `.xlsx` 文件；
- 模板已选择，文件存在且扩展名为 `.xlsx`；
- 至少为一个单据配置了非空统计字段。

> 点击“开始处理”时还会额外检查是否勾选了待处理文件；输出目录会自动创建，不再是启用条件。

---

## 处理逻辑

### 1. 单据名提取

从文件名中只保留中文字符，并去掉“月”字；若结果为空，则回退为去掉扩展名的文件名。例如：

| 源文件名 | 单据名 |
|---|---|
| `01销售出库单_2-189.xlsx` | `销售出库单` |
| `成本调整单2月172#.xlsx` | `成本调整单` |
| `其他出库单（全部）175.xlsx` | `其他出库单全部` |

单据名同时用作字段映射的键和模板工作表的名称。`modules/excel_data_tool/ui/main_window.py` 与 `modules/excel_data_tool/core/process_worker.py` 中的提取规则必须保持一致。

### 2. 读取与统计

程序先按单据类型确定表头行，读取源文件后：

- 删除第一列包含“小计 / 合计”的行；
- 只保留配置的目标字段列；
- 删除全空行；
- 对分组列做向下填充（`ffill`），再分组求和；
- 在末尾追加一行“合计”。

各单据类型的处理规则：

| 单据类型 | 表头行 | 字段数 | 分组列 | 特殊处理 |
|---|---:|---:|---|---|
| `完工入库成本查询` | 第 3 行 | 4 | 前 2 列 | 前 2 列向下填充 |
| `折旧明细表` | 第 4 行 | 11 | 前 2 列 | 前 2 列向下填充，其余数值列空值补 0 |
| `其他出库单`、`其他入库单`、`销售出库单`、`销售退货单`、`成本调整单` | 第 1 行 | 5 | 前 4 列 | 前 4 列向下填充 |
| 其他单据（如 `采购退料单`、`生产领料单`、`盘盈单` 等） | 第 1 行 | 4 | 前 3 列 | 前 3 列向下填充 |

`成本调整单` 汇总后会按 `物料编码 | 物料名称 | 调整金额 | 调整原因 | 仓库` 重新排列列顺序。

> 配置的字段数、顺序需与上述规则及模板列结构匹配，否则可能统计失败或输出错列。

### 3. 写入模板

- 在模板中查找与单据名同名的工作表；找不到时该文件记为失败。
- 输出文件只保留该工作表，其余工作表会被删除。
- 数据从第 3 行开始写入；`折旧明细表` 从第 4 行开始（模板前几行为表头）。
- 数据区域自动加细边框，并设置“缩小字体填充”对齐。
- 输出文件命名为“源文件名去扩展名 + `.xlsx`”，保存到 `<源目录>/已生成`；同名文件会被覆盖。

### 4. 跳过与失败

- 未配置统计字段的文件会被**跳过**，不计入成功/失败数量，日志末尾单独统计“未配置统计字段”数量。
- 模板中缺少对应工作表、读取异常或写入异常的文件会计入**失败**，并继续处理后续文件。
- 全部结束后弹出结果提示；若勾选了自动打开，则打开 `已生成` 目录。

---

## 配置文件

程序按“程序所在目录”定位配置：

- 源码运行：项目根目录下的 `config/`；
- 打包运行：exe 同级目录下的 `config/`（单文件打包内置的 `app_channel.json` 作为兜底）。

### 1. `config/app_channel.json`（全局版本与更新渠道）

供 `core/version.py` 读取，控制主窗口版本号、更新渠道和打包产物名：

| 字段 | 说明 |
|---|---|
| `channel` | 更新渠道：`github` 或 `gitee`，非法值回落为 `github` |
| `version` | 当前版本号，纯数字点分段，不带 `v` 前缀（如 `1.1`）；缺失或非法时使用默认值 |
| `channels.github.owner` / `repository` | GitHub 仓库归属 |
| `channels.gitee.owner` / `repository` | Gitee 仓库归属 |

查找顺序：打包后优先 exe 同级 `config/app_channel.json`，其次打包内置文件，源码运行读取项目根目录 `config/app_channel.json`。字段缺失时使用 `core/version.py` 内置默认值。

发布产物命名为 `ExcelDataTool_v{version}_windows_x64.exe`，Release Tag 为 `v{version}`；更新时按该固定命名从 Release 附件中查找更新包。

### 2. `config/app_config.json`（凭证处理模块）

| 字段 | 说明 |
|---|---|
| `last_source_dir` | 上次选择的源文件目录 |
| `last_template` | 上次选择的模板路径 |
| `field_mapping` | 单据名 → 统计字段（多个字段以竖线分隔）的映射 |

模块还支持可选的 `config/default_mapping.json`（默认 `{}`）：启动时先加载默认映射，再由 `app_config.json` 中的用户配置覆盖，可用于集中维护标准字段、随程序分发。

配置在路径变化、保存/删除字段映射、关闭主窗口或执行更新前自动写回，无需手动编辑。

---

## 自动更新

- **触发方式**：
  - 启动后约 0.5 秒静默检查一次，无新版、检查失败均不打扰用户；
  - 点击主窗口右上角“检查更新”手动检查，可看到“已是最新版本”或失败原因；
  - 模块存在运行中的后台任务时，手动检查会提示等任务结束，静默检查直接跳过。
- **检查**：`core/updater.py` 通过当前渠道的 Provider 请求最新 Release（GitHub `releases/latest`、Gitee `api/v5/.../releases/latest`），比较版本号并查找命名符合 `ExcelDataTool_v{version}_windows_x64.exe` 的附件；附件接口未返回直链时按渠道固定下载路由拼接。
- **弹窗与下载**：发现新版本时弹出更新对话框，展示更新日志（`body` / `description`）与下载进度；若只有新版本但尚未上传对应平台更新包，仅提示版本信息，不进入下载。
- **安装替换**：下载完成后先保存所有模块配置，再生成临时批处理脚本：等待当前进程退出 → 备份旧 exe → 覆盖新 exe → 校验文件大小 → 启动新进程 → 启动成功删除备份；任一步失败则恢复备份回滚。更新过程中若检测到任务重新变为运行中，会中止替换并提示。

---

## 打包说明

`ExcelDataTool.spec` 使用 PyInstaller 打包单文件 exe：

- 打包前修改 `config/app_channel.json` 中的 `channel` 与 `version`：
  - `channel` 控制打包出的 exe 检查哪个仓库的更新（`github` 或 `gitee`）；
  - `version` 决定产物名 `ExcelDataTool_v{version}_windows_x64.exe`，对应 Release Tag 为 `v{version}`，上传附件必须使用该文件名；
- 两个渠道产物同名，靠输出目录区分，建议分别输出到 `dist/github`、`dist/gitee`；
- 内置资源：`assets/app.ico`、`assets/icon_upgrade.svg`、`config/app_channel.json` 及 `certifi` 证书文件；
- 排除大量未使用的 Qt 模块（WebEngine、QML/Quick、多媒体、3D、Charts 等）以减小体积；
- 图标使用 `assets/app.ico`，窗口为无控制台模式。

> 打包命令需在项目根目录执行（spec 使用相对路径读取 `assets/` 与 `config/`）：
>
> ```bash
> # 示例：先改好 app_channel.json 的 channel / version，再按渠道分别输出
> pyinstaller --noconfirm --clean --distpath dist/gitee ExcelDataTool.spec
> # GitHub 渠道把 distpath 换成 dist/github，并将 channel 改为 github
> ```

---

## 已知限制与注意事项

- **仅支持 `.xlsx`**：不支持老版 `.xls`（运行环境未安装 `xlrd`）。
- **源文件表头位置固定**：不同单据类型的表头行按上表硬编码，源文件格式变化时需同步调整 `modules/excel_data_tool/core/process_worker.py`。
- **模板 sheet 名必须与单据名一致**，否则处理失败。
- **输出目录固定为源目录下的 `已生成`**，处理时自动创建；每个源文件生成一个输出文件，同名结果会被覆盖，而不是合并为一个工作簿。
- **合计行会作为数据写入模板**，模板中无需预留合计行。
- 配置中的历史路径是本机记录，复制到其他电脑后需重新选择目录。
- 字段名必须与源 Excel 中的列名完全一致（含全角括号、空格等）。
- `config/` 目录默认不纳入版本管理（`app_channel.json` 除外）。`app_channel.json` 已内置进 exe 作为兜底，单文件分发无需额外携带 `config/`；但若 exe 同级存在旧的 `config/app_channel.json`，它会覆盖内置配置，可能导致检查更新走错仓库或版本号显示不一致，分发时注意不要带上旧配置。

---

## 开发说明

- `app/main_window.py`：只负责界面、导航、模块注册、全局更新入口；通过 `save_all_configs()` 与 `has_running_task()` 聚合各模块能力。
- `app/update_dialog.py`：`UpdateDialog` 展示版本/日志/进度，`UpdateController` 负责检查、下载、应用更新的完整流程，供主窗口统一调用。
- `core/updater.py`：与业务无关的应用级更新服务，包含 `AppUpdater`、`CheckUpdateWorker`、`DownloadUpdateWorker` 及替换批处理生成逻辑。
- `core/update_providers/`：每个渠道一个 Provider，统一输出 `has_update / latest_version / notes / asset_url / message` 结构；新增渠道时继承 `BaseUpdateProvider` 并在工厂中注册。
- `modules/excel_data_tool/ui/main_window.py`：模块界面与交互，耗时处理通过 `ExcelProcessWorker` 子线程完成。
- `modules/excel_data_tool/core/process_worker.py`：遍历勾选文件、调度单文件处理、回传日志/进度/计数；单文件业务逻辑集中在 `handle_single_file()`。
- `modules/excel_data_tool/core/excel_writer.py`：纯 Excel 写入逻辑，不依赖 Qt。
- 新增单据类型时，通常需要同步修改：
  1. `app_config.json` / `default_mapping.json` 中的字段映射；
  2. `process_worker.py` 中的表头行与分组规则（如属于新的特殊类型）；
  3. 模板中新增同名工作表。
