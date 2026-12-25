# 离线模型历史版本记录

本文档记录豆包输入法 macOS 历次离线语音模型变化、各模型历史 MD5 以及客户端版本对应关系。各版本完整配置、词表清单、联网说明、解包报告与架构图保存在对应 Git Tag（`macos_<VERSION>`）。

## 历史版本总览

按模型代次从新到旧排列（只有模型列表、权重、容器或推理结构变化时才新增行；连续没换模型的客户端合并为一个区间）。

| 代次与客户端范围 | 首次记录 | 包含的模型 | 容器与格式 | 主要变化 |
| :--- | :--- | :--- | :--- | :--- |
| **第 2 代**<br>`1.1.1` – `1.2.1`（当前） | `2026-11-18` | 专业版 `1.5`（1.48 GB）+ 通用版 `1.8`（463 MB）+ 上下文 `1.1`（108 MB） | FLUTE v3 / v2（6 文件）· MNN `.packed` + VAD `.pthlite` | 单模型拆成专业版（独立权重 / 29 层非流式解码 / Metal）和通用版（`share_weight: true` / 复用 880 维 `audio_proj`）；ASR 改用 MNN `.packed` 与 `AsrContextExecutor`；新增 `TailVadProbeActor`、`rag_words` 和 18.5 s 分段上限；移除 `non_s_draft.pthlite` 与 `model_md5s.txt` |
| **第 1 代**<br>`1.1.0` | `2026-11-10` | 单主模型 `1.8`（825 MB）+ 上下文 `1.1`（108 MB） | FLUTE v3（20 文件）· Panther Lite `.pthlite` | 初版离线架构：`AsrExecutorWithContext`，24 层 Conformer + 12 层流式 / 28 层上下文解码，18.2 s 分段，含 2 层 `non_s_draft.pthlite` 与 `model_md5s.txt`（归档见 [`macos_1.1.0`](https://github.com/iF2007/doubao-ime-analysis/tree/macos_1.1.0)） |

## 各模型历史版本

按逻辑模型名分别建表、最新版本放最上面。如果只有某一个模型更新，只在对应分表加一行，其余未变的模型只扩大「适用客户端」范围。历史源包可通过 [OFFLINE_MODEL_DOWNLOAD.md](OFFLINE_MODEL_DOWNLOAD.md) 里的 CDN 模板替换 `<MD5>` 核对。

### 专业版 ASR（`acllm_pro_model_mac`）

| 版本与标签 | 适用客户端 | 大小 | 容器与结构 | 源包 MD5 | 说明 |
| :--- | :--- | ---: | :--- | :--- | :--- |
| `1.5` · `LiteASRP_v1.2.0_7` | `1.1.1` – `1.2.1` | 1.48 GB | FLUTE v3（343 B / 6 文件）· MNN `.packed` | `4f19c90670291b502a4dd34b936e5f2f` | 首次加入；流式 CPU（12 层）与非流式 Metal（29 层）权重独立 |

### 通用版 ASR（`acllm_general_model_mac`）

| 版本与标签 | 适用客户端 | 大小 | 容器与结构 | 源包 MD5 | 说明 |
| :--- | :--- | ---: | :--- | :--- | :--- |
| `1.8` · `LiteASRm_v1.0.1_5` | `1.1.1` – `1.2.1` | 463 MB | FLUTE v2（331 B / 6 文件）· MNN `.packed` | `a6846b0a91ac8a9579468e252c1da2e5` | 首次加入；`share_weight: true`，非流式复用 880 维 `audio_proj`（4× 下采样） |

### 上下文辅助（`acllm_context_model_mac`）

| 版本 | 适用客户端 | 大小 | 格式与内容 | 源包 MD5 | 说明 |
| :--- | :--- | ---: | :--- | :--- | :--- |
| `1.1` | `1.1.0` – `1.2.1` | 108 MB | ZIP（`cppjieba_dict`、`ner_model`、`pinyin_dict`） | `32c387bc13445d1b020077c168c0d2c9` | 自 `1.1.0` 起未变化 |

### 已停用：单主模型（`acllm_main_model_mac`）

| 版本与标签 | 适用客户端 | 大小 | 容器与结构 | 源包 MD5 | 说明 |
| :--- | :--- | ---: | :--- | :--- | :--- |
| `1.8` · `LiteASRP_v1.1.2_6` | `1.1.0` | 825 MB | FLUTE v3（1,143 B / 20 文件）· `.pthlite` | `c31bdfbd138e9beac48e02672f98f1e8` | `1.1.1` 起拆为专业版与通用版；完整内容见 [`macos_1.1.0`](https://github.com/iF2007/doubao-ime-analysis/tree/macos_1.1.0) |

## 客户端版本记录

记录每次检查过的 macOS 客户端对应的模型代次与变化情况（最新在最上面）。

| 客户端版本 | 记录日期 | 模型变化 | [所属代次](#历史版本总览) | 主程序 SHA-256（前 12 位） | Git Tag |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `1.2.1`（`1020102`） | `2026-12-24` | 无变化 | 第 2 代 | `f10720264429` | [`macos_1.2.1`](https://github.com/iF2007/doubao-ime-analysis/tree/macos_1.2.1) |
| `1.1.2`（`1010202`） | `2026-11-25` | 无变化 | 第 2 代 | `c36348f714eb` | [`macos_1.1.2`](https://github.com/iF2007/doubao-ime-analysis/tree/macos_1.1.2) |
| `1.1.1`（`1010103`） | `2026-11-18` | 架构大改 | 第 2 代 | `8544564ffffa` | [`macos_1.1.1`](https://github.com/iF2007/doubao-ime-analysis/tree/macos_1.1.1) |
| `1.1.0`（Build `1`） | `2026-11-10` | 首次记录 | 第 1 代 | `5b48748fa639` | [`macos_1.1.0`](https://github.com/iF2007/doubao-ime-analysis/tree/macos_1.1.0) |

## 更新规则

为了让表格一直保持简洁易读，更新本文档时按以下规则处理：

1. **模型没变只改区间**：只有主程序升级而离线模型没变时，不在「历史版本总览」或「各模型历史版本」里加行，只把区间上限改成新版本，并在「客户端版本记录」顶部加一行。
2. **单模型更新只动对应表**：如果只升级了一个模型，在「历史版本总览」顶部新增一代，只在该模型分表顶部加一行，其余未变模型只更新适用客户端区间。
3. **表格保持精简**：每张表控制在 5 至 6 列、新记录放上面。[README.md](README.md#模型演进概览) 只放最近 5 代模型的简表，完整记录放这里。
4. **过长时折叠**：任一分表或「客户端版本记录」超过 8 行时，把第 9 行及更早的记录折进 `<details><summary>展开更早记录</summary>`；停用模型超过 3 个时折叠整个停用小节。
