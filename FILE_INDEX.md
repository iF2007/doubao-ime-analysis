# 文件索引

本分支（`main`，对应 macOS `1.2.1`）共包含 **36 个文件**，可使用 `python3 scripts/validate_repo.py` 核对索引与跟踪文件是否一致。历史模型变更见 [MODEL_HISTORY.md](MODEL_HISTORY.md)，各版本完整快照归档在 Git Tag（`macos_<VERSION>`）。

| 目录 | 文件数 | 用途 |
| :--- | ---: | :--- |
| [根目录](#根目录) | 10 | 入口文档、模型演进台账、Agent 指南与 Prompt、CDN 直链与 LuLu 规则、环境与依赖 |
| [scripts/](#scripts) | 2 | 本机安装盘点与仓库一致性门禁脚本 |
| [model-analysis/](#model-analysis) | 9 | FLUTE v2 与 v3 验证解包脚本、根种子和校验报告 |
| [model-config/](#model-config) | 3 | 专业版与通用版配置及 fbank 参数 |
| [lexicon-analysis/](#lexicon-analysis) | 4 | 词表混淆解密/验证脚本、随包词典与在线更新分析及清单 |
| [diagrams/](#diagrams) | 3 | 架构图与 Graphviz 源码 |
| [comparison/](#comparison) | 5 | 公开模型对比、静态标记与来源链接 |

## 根目录

下表列出仓库根目录中的文件与职责。

| 文件 | 职责 |
| :--- | :--- |
| [.gitignore](.gitignore) | 忽略本机解包数据、模型权重文件、LuLu 备份与缓存 |
| [AGENTS.md](AGENTS.md) | AI Agent 版本更新流程、核验门禁与分工规范 |
| [FILE_INDEX.md](FILE_INDEX.md) | 仓库文件职责清单 |
| [MODEL_HISTORY.md](MODEL_HISTORY.md) | 离线模型代际演进、分模型线历史 MD5 台账与客户端版本映射 |
| [OFFLINE_MODEL_DOWNLOAD.md](OFFLINE_MODEL_DOWNLOAD.md) | 离线模型 CDN 直链、下载调度协议、域名分类与 LuLu 防火墙规则 |
| [PRIVACY.md](PRIVACY.md) | 收录范围、隐私脱敏与合规约束 |
| [README.md](README.md) | 仓库入口、分析全景、核心结论、资产总览与复现命令 |
| [UPDATE_PROMPT.md](UPDATE_PROMPT.md) | 新版发布时的复用更新 Prompt |
| [environment.json](environment.json) | 应用指纹、离线模型与随包词典元数据及分析环境 |
| [requirements.txt](requirements.txt) | 验证与解包脚本的 Python 依赖 |

## scripts/

下表列出自动化盘点与校验脚本。

| 文件 | 职责 |
| :--- | :--- |
| [scripts/inspect_installation.py](scripts/inspect_installation.py) | 只读盘点本机应用与模型指纹、全包扫描，并按需刷新元数据 JSON |
| [scripts/validate_repo.py](scripts/validate_repo.py) | 校验 JSON、文件索引、链接、隐私脱敏、跨文件版本一致性与本地模型 |

## model-analysis/

下表列出容器分析文档、解密工具、种子与校验报告。

| 文件 | 职责 |
| :--- | :--- |
| [model-analysis/CONTAINER_AND_DECRYPTION.md](model-analysis/CONTAINER_AND_DECRYPTION.md) | FLUTE v2 与 v3 容器结构、密钥派生算法、XOR 还原与内部文件清单 |
| [model-analysis/verify_container.py](model-analysis/verify_container.py) | 验证 FLUTE v2 与 v3 容器头、派生密钥并校验目录表结构 |
| [model-analysis/extract_model.py](model-analysis/extract_model.py) | 4 MiB 流式解包或 `--verify-only` 逐文件校验 |
| [model-analysis/flute-v3-seed.bin](model-analysis/flute-v3-seed.bin) | FLUTE v3 密钥派生所需的 32 字节固定根种子 |
| [model-analysis/container-verify-pro.json](model-analysis/container-verify-pro.json) | 专业版目录解密与结构验证报告 |
| [model-analysis/container-verify-general.json](model-analysis/container-verify-general.json) | 通用版明文目录验证报告 |
| [model-analysis/extraction-report-pro.json](model-analysis/extraction-report-pro.json) | 专业版 6 个内部文件的大小、MD5 与 SHA-256 |
| [model-analysis/extraction-report-general.json](model-analysis/extraction-report-general.json) | 通用版 6 个内部文件的大小、MD5 与 SHA-256 |
| [model-analysis/key-derivation-vectors.json](model-analysis/key-derivation-vectors.json) | 真实及合成元数据案例的密钥派生测试向量与验证记录 |

## model-config/

下表列出提取出的模型配置文件。

| 文件 | 职责 |
| :--- | :--- |
| [model-config/pro-config.yaml](model-config/pro-config.yaml) | 专业版完整配置（管道、VAD、Prompt 模板与 Metal 调度） |
| [model-config/general-config.yaml](model-config/general-config.yaml) | 通用版完整配置（共享权重、880 维特征复用与跨平台调度） |
| [model-config/asr/feature_extractor/fbank.conf](model-config/asr/feature_extractor/fbank.conf) | 16 kHz、80 维 ASR fbank 特征参数（专业版与通用版共用） |

## lexicon-analysis/

下表列出词表分析文档、混淆解密与验证脚本和清单元数据。

| 文件 | 职责 |
| :--- | :--- |
| [lexicon-analysis/LEXICON_ANALYSIS.md](lexicon-analysis/LEXICON_ANALYSIS.md) | 随包词典、混淆解密算法、上下文辅助包、在线拉取与同步接口及更新频率分析 |
| [lexicon-analysis/verify_lexicon.py](lexicon-analysis/verify_lexicon.py) | 校验随包词典哈希、`GeneralTrie` 边界、记录流与 `DecryptChar`/`16`/`32` 往返自检（纯标准库） |
| [lexicon-analysis/extract_lexicon.py](lexicon-analysis/extract_lexicon.py) | 还原混淆文件名并解码 15 份 `GeneralTrie` 词典为 UTF-8 TSV/TXT（支持 `--verify-only`） |
| [lexicon-analysis/bundled-lexicon-inventory.json](lexicon-analysis/bundled-lexicon-inventory.json) | `OimeEngineResources.bundle` 33 个文件与 `acllm_context_model_mac` 15 个有效文件的元数据、编码、混淆参数、哈希与更新策略 |

## diagrams/

下表列出架构图文件与源码。

| 文件 | 职责 |
| :--- | :--- |
| [diagrams/README.md](diagrams/README.md) | 架构图图例与重新渲染命令 |
| [diagrams/doubao-asr-architecture.dot](diagrams/doubao-asr-architecture.dot) | 架构图 Graphviz 源码 |
| [diagrams/doubao-asr-architecture.png](diagrams/doubao-asr-architecture.png) | 已渲染架构图 |

## comparison/

下表列出结构对比文档、静态扫描数据和外部资料索引。

| 文件 | 职责 |
| :--- | :--- |
| [comparison/ARCHITECTURE_COMPARISON.md](comparison/ARCHITECTURE_COMPARISON.md) | 双模型架构差异，以及与 Seed-ASR、LiteASR 和实时语音模型的对比 |
| [comparison/packed-mnn-layers.json](comparison/packed-mnn-layers.json) | 专业版与通用版 `.packed` 内嵌 `.mnn` 子模型与层索引扫描记录 |
| [comparison/public-references.json](comparison/public-references.json) | 公开 `lite-whisper-large-v3-turbo` 配置摘录与论文元数据 |
| [comparison/runtime-markers.json](comparison/runtime-markers.json) | 主程序静态算子、MNN 与 AcLLM 相关标记 |
| [comparison/sources.json](comparison/sources.json) | LiteASR 固定提交与官方资料链接 |
