# cubin_cfg_html

Reusable single-file HTML viewer for NVIDIA `cubin` control-flow graphs.

面向 NVIDIA `cubin` 控制流图的可复用单文件 HTML 查看器。

It converts `nvdisasm -bbcfg -poff` output into an offline HTML page with:

它会把 `nvdisasm -bbcfg -poff` 的输出转换成一个离线 HTML 页面，提供：

- left panel: zoomable and draggable basic-block CFG
- function tabs: switch between functions found in the cubin
- click-to-inspect: click any BB node to view its full code on the right
- instruction search: search instruction substrings such as `BRA`, `LDTM`, `STS.128`, or `TCGEN05`
- search-aware highlighting: matching BBs are highlighted in the graph and matching lines are highlighted in the code panel
- search results panel: click a matched line to jump directly to the corresponding BB
- pinned-search path analysis: pin instruction searches, choose From/To endpoints, and trace directed CFG paths between the matching blocks
- fixed-family pipeline analysis: open a separate in-app analysis interface that groups `LDTM.*`, `STTM.*`, `UTMALDG.2D`, `UTMASTG.2D`, and `UTCHMMA` into distinct `entry -> target -> exit` CFG flows
- zero web dependencies: no Graphviz, no browser CDN, no extra Python package

- 左侧面板：可缩放、可拖拽的 basic block CFG
- 函数页签：在同一个 cubin 的多个函数之间切换
- 点击查看：点击任意 BB 节点，在右侧查看完整代码
- 指令搜索：支持搜索 `BRA`、`LDTM`、`STS.128`、`TCGEN05` 等指令子串
- 搜索联动高亮：命中的 BB 会在图中高亮，命中的代码行会在右侧代码面板中高亮
- 搜索结果面板：点击命中的结果可直接跳转到对应 BB
- 基于 pinned 搜索的路径分析：先 pin 两个指令搜索，再选择 From/To，按匹配到的 BB 在当前 CFG 里追踪有向路径
- 固定指令族 pipeline analysis：在同一个 HTML 里打开独立分析界面，把 `LDTM.*`、`STTM.*`、`UTMALDG.2D`、`UTMASTG.2D`、`UTCHMMA` 按 `entry -> target -> exit` 的完整 CFG 流程分组展示
- 无额外网页依赖：不需要 Graphviz，不需要浏览器 CDN，也不需要额外 Python 包

## 中文说明

这个工具的核心目标不是单纯把 DOT 画出来，而是把 `cubin` 中的 CFG 和 SASS 组织成一个便于反复分析的离线 HTML。

适合的场景包括：

- 观察复杂 kernel 中的 basic block 跳转关系
- 点击 BB 后查看块内完整 SASS
- 按指令类别搜索和高亮，例如 `UTCHMMA`、`LDTM.x8`、`STTM.x8`
- 对不同搜索结果做持续高亮和对比
- 继续扩展成更强的分析工具，例如后续的 data-hint 分析

目前工程设计为“生成器 + 产物 HTML”模式：

- 生成器负责读取 `cubin` 或 `dot`
- 最终输出是一个单文件 HTML
- 后续生成的 HTML 会自动继承通用交互能力

## 当前扩展能力

除基础浏览功能外，当前版本还已经支持：

- BB 点击查看详情
- 指令搜索
- 搜索结果跳转
- 基于 pinned 搜索的路径分析
- BB 高亮
- 代码行高亮
- 多函数切换
- 图拖拽和缩放
- `Fit Graph` 自动聚焦当前函数图
- `Pipeline Analysis` 独立分析界面入口，专门看目标指令族的完整 CFG 流程
- `Find Path` 基于已 pin 的指令搜索查找有向 CFG 路径，并把选中的路径同步高亮到图和代码区
- `Pinned Only Path` 可以把当前选中块的上下游高亮限制在已 pin 的 BB 上

后续如果继续扩展，建议优先保持“可复用生成器”的方式，不要把功能写成只对单个样例 HTML 生效的临时补丁。

## Requirements

- `python3`
- `nvdisasm`

## 中文依赖说明

- `python3`
- `nvdisasm`

其中 `nvdisasm` 用于从 `cubin` 生成 `bbcfg` DOT/反汇编信息；如果没有 `nvdisasm`，就只能从已有的 DOT 输入继续生成 HTML。

## Quick Start

Generate HTML directly from a cubin:

直接从 `cubin` 生成 HTML：

```bash
python3 generate_cfg_html.py \
  ../thor_cutil_test/thor_matmul_tmtntk_ir_study/artifacts/tm_256_tn_256_tk_128/cubin/matmul_kernel_m.cubin \
  examples/matmul_kernel_m_cfg.html
```

This writes a single HTML file:

- viewer + pinned-search path analysis + fixed-family pipeline analysis: `examples/matmul_kernel_m_cfg.html`

现在只写出一个 HTML 文件：

- 主查看器 + pinned 搜索路径分析 + 固定指令族 pipeline analysis：`examples/matmul_kernel_m_cfg.html`

If you also want the raw DOT saved:

如果你还想同时保存原始 DOT：

```bash
python3 generate_cfg_html.py \
  ../thor_cutil_test/thor_matmul_tmtntk_ir_study/artifacts/tm_256_tn_256_tk_128/cubin/matmul_kernel_m.cubin \
  examples/matmul_kernel_m_cfg.html \
  --save-dot examples/matmul_kernel_m_cfg.dot
```

You can also render from a previously saved DOT file:

也可以直接从之前保存的 DOT 文件生成 HTML：

```bash
python3 generate_cfg_html.py \
  examples/matmul_kernel_m_cfg.dot \
  examples/matmul_kernel_m_cfg_from_dot.html \
  --input-format dot
```

## Analysis Views

`Find Path` works on pinned instruction searches. Choose two pinned searches as From/To, then trace directed CFG paths between their matching BB sets. The selected path is highlighted in the graph and code panel. `Swap From/To` flips the direction. `Pinned Only Path` only constrains upstream/downstream focus highlighting for the currently selected block.

`Pipeline Analysis` is the fixed-family analysis view. It tracks only `LDTM.*`, `STTM.*`, `UTMALDG.2D`, `UTMASTG.2D`, and `UTCHMMA`, then deduplicates their `entry -> target -> exit` CFG flow slices.

## 分析视图

`Find Path` 基于已 pin 的指令搜索工作。选择两个 pinned 搜索作为 From/To，就可以在当前函数里追踪两个匹配 BB 集合之间的有向 CFG 路径；选中的路径会同步高亮到图和代码区。`Swap From/To` 用来交换方向。`Pinned Only Path` 只限制当前选中块的上下游高亮，不影响 `Find Path` 本身的路径搜索。

`Pipeline Analysis` 是固定指令族分析入口，只跟踪 `LDTM.*`、`STTM.*`、`UTMALDG.2D`、`UTMASTG.2D` 和 `UTCHMMA`，并把它们对应的 `entry -> target -> exit` CFG 流程切片去重后展示。

## HTML Interaction

- drag on the graph canvas to pan
- mouse wheel to zoom
- `Fit Graph` to recenter the current function
- `Find Block` to jump to a BB by substring match such as `BB6` or `.L_x_45`
- `Find Instr` to search instruction text across the current function
- `Clear Instr` to reset instruction search state
- click a node to inspect the full block code
- click any instruction-search result to jump to the matching BB and matching line
- pin at least two instruction searches, then use `Find Path` to search directed CFG paths between the selected endpoints
- `Swap From/To` swaps the two path endpoints, and `Pinned Only Path` limits upstream/downstream focus highlighting to pinned BBs
- click `Pipeline Analysis` to open the separate in-app entry-to-exit tracked-instruction analysis view
- note: each `Distinct CFG Flow` card is a reachability-based CFG slice, not a globally shortest path; only the `Entry path example` / `Exit path example` rows are shortest-path examples

## 中文交互说明

- 在图区域按住拖拽可以平移画布
- 鼠标滚轮可以缩放
- `Fit Graph` 可以把当前函数的图重新居中
- `Find Block` 可按子串搜索 BB，例如 `BB6` 或 `.L_x_45`
- `Find Instr` 可在当前函数中搜索指令文本
- `Clear Instr` 可清空当前指令搜索状态
- 点击节点可以查看对应 BB 的完整代码
- 点击搜索结果可以跳转到对应 BB 和对应代码行
- 先 pin 至少两个指令搜索，再点击 `Find Path` 就能在当前 CFG 里查找两个端点之间的有向路径
- `Swap From/To` 可以交换两个路径端点，`Pinned Only Path` 会把当前选中块的上下游高亮限制在已 pin 的 BB 上
- 点击 `Pipeline Analysis` 可打开内嵌的目标指令流程分析界面
- 注意：每张 `Distinct CFG Flow` 卡片表示的是基于可达关系提取出的 CFG 流程切片，不是全局最短路径；只有卡片里的 `Entry path example` / `Exit path example` 是最短路径示例

## 工程建议

如果后续继续扩展这个项目，建议遵循下面几条：

- 优先修改 [generate_cfg_html.py](generate_cfg_html.py)，不要只改生成后的单个 HTML
- 每次改动后，重生成一次样例 HTML 验证行为
- 如果浏览器行为和代码不一致，先排查缓存问题，再检查生成后的 HTML 脚本
- 对于“执行路径”和“数据关系”要分开设计，不要混成一个按钮

常用验证命令：

```bash
python3 -m py_compile generate_cfg_html.py pipeline_flow_report.py
```

## Notes

- The graph layout is generated locally in the HTML tool. It does not depend on `dot`.
- The viewer is optimized for CFG exploration, not for exact reproduction of NVIDIA's DOT styling.
- Large kernels are still usable because the right panel shows the code only for the selected block.
- Instruction search is a reusable built-in feature of the generator, so all future HTML outputs from this tool inherit it automatically.

## License

This project is licensed under the PolyForm Noncommercial License 1.0.0. It is available for noncommercial use. Commercial use requires separate permission from the licensor.

See [LICENSE](LICENSE) and [NOTICE](NOTICE).

## 中文补充说明

- 图布局是在本地 HTML 工具里生成的，不依赖 `dot`
- 这个查看器更偏向 CFG 探索和分析，不追求完全复刻 NVIDIA 原始 DOT 样式
- 对于大 kernel，右侧只显示当前选中 BB 的代码，因此仍然可用
- 指令搜索是生成器内建能力，因此未来生成的 HTML 会自动继承这部分功能

## 中文许可证说明

本项目使用 PolyForm Noncommercial License 1.0.0，仅允许非商业用途。商业使用需要获得 licensor 的单独授权。

详见 [LICENSE](LICENSE) 和 [NOTICE](NOTICE)。
