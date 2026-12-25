# 文件索引

本分支（`main`，对应 macOS `1.2.1`）共包含 **54 个文件**，可运行 `python3 scripts/validate_repo.py` 检查索引与 Git 跟踪文件是否一致。历史版本记录见 [MODEL_HISTORY.md](MODEL_HISTORY.md)，旧版本完整内容保存在 Git Tag（`macos_<VERSION>`）。

| 目录 | 文件数 | 用途 |
| :--- | ---: | :--- |
| [根目录](#根目录) | 10 | 入口说明、历史版本记录、Agent 更新指南与 Prompt、CDN 直链与 LuLu 规则、环境信息与依赖 |
| [scripts/](#scripts) | 2 | 本机信息读取与仓库一致性检查脚本 |
| [model-analysis/](#model-analysis) | 9 | FLUTE v2 / v3 校验解包脚本、根种子与校验报告 |
| [model-config/](#model-config) | 3 | 专业版与通用版配置及 fbank 参数 |
| [lexicon-analysis/](#lexicon-analysis) | 22 | 词典混淆解密/校验脚本、分析文档、文件清单与格式演示样本 |
| [diagrams/](#diagrams) | 3 | 架构图与 Graphviz 源码 |
| [comparison/](#comparison) | 5 | 模型对比文档、二进制标记与参考资料链接 |

## 根目录

| 文件 | 用途 |
| :--- | :--- |
| [.gitignore](.gitignore) | 忽略本机解包文件、模型权重、LuLu 备份与缓存 |
| [AGENTS.md](AGENTS.md) | AI Agent 版本更新步骤、检查项与分工说明 |
| [FILE_INDEX.md](FILE_INDEX.md) | 仓库文件清单 |
| [MODEL_HISTORY.md](MODEL_HISTORY.md) | 历次离线模型变化、各模型历史 MD5 与客户端版本对应关系 |
| [OFFLINE_MODEL_DOWNLOAD.md](OFFLINE_MODEL_DOWNLOAD.md) | 离线模型 CDN 直链、下载参数、域名分类与 LuLu 防火墙规则 |
| [PRIVACY.md](PRIVACY.md) | 收录范围、隐私脱敏与使用限制 |
| [README.md](README.md) | 仓库入口、内容总览、核心结论、模型与词表总表及复现命令 |
| [UPDATE_PROMPT.md](UPDATE_PROMPT.md) | 新版本发布时可复用的更新 Prompt |
| [environment.json](environment.json) | 应用指纹、离线模型与随包词典摘要及分析环境 |
| [requirements.txt](requirements.txt) | ASR 模型校验与解包脚本的 Python 依赖 |

## scripts/

| 文件 | 用途 |
| :--- | :--- |
| [scripts/inspect_installation.py](scripts/inspect_installation.py) | 只读读取本机应用与模型指纹、扫描安装包，并按需刷新 JSON 数据 |
| [scripts/validate_repo.py](scripts/validate_repo.py) | 检查 JSON 格式、文件索引、链接、隐私脱敏、版本号一致性和本地模型/词典 |

## model-analysis/

| 文件 | 用途 |
| :--- | :--- |
| [model-analysis/CONTAINER_AND_DECRYPTION.md](model-analysis/CONTAINER_AND_DECRYPTION.md) | FLUTE v2 与 v3 格式结构、密钥派生步骤、XOR 还原公式与内部文件列表 |
| [model-analysis/verify_container.py](model-analysis/verify_container.py) | 校验 FLUTE v2 与 v3 文件头、派生密钥和目录结构 |
| [model-analysis/extract_model.py](model-analysis/extract_model.py) | 按 4 MiB 分块解包或 `--verify-only` 逐文件校验 |
| [model-analysis/flute-v3-seed.bin](model-analysis/flute-v3-seed.bin) | FLUTE v3 密钥派生用的 32 字节固定根种子 |
| [model-analysis/container-verify-pro.json](model-analysis/container-verify-pro.json) | 专业版目录解密与结构校验报告 |
| [model-analysis/container-verify-general.json](model-analysis/container-verify-general.json) | 通用版明文目录校验报告 |
| [model-analysis/extraction-report-pro.json](model-analysis/extraction-report-pro.json) | 专业版 6 个内部文件的大小、MD5 与 SHA-256 |
| [model-analysis/extraction-report-general.json](model-analysis/extraction-report-general.json) | 通用版 6 个内部文件的大小、MD5 与 SHA-256 |
| [model-analysis/key-derivation-vectors.json](model-analysis/key-derivation-vectors.json) | FLUTE v3 密钥派生向量（含早期 1,143 B 真实案例与 1,144 B 合成案例） |

## model-config/

| 文件 | 用途 |
| :--- | :--- |
| [model-config/pro-config.yaml](model-config/pro-config.yaml) | 专业版完整配置（识别流程、VAD、Prompt 模板与 Metal 运行设置） |
| [model-config/general-config.yaml](model-config/general-config.yaml) | 通用版完整配置（共用权重、880 维特征复用与跨平台运行设置） |
| [model-config/asr/feature_extractor/fbank.conf](model-config/asr/feature_extractor/fbank.conf) | 16 kHz、80 维 ASR fbank 特征参数（两套模型共用） |

## lexicon-analysis/

| 文件 | 用途 |
| :--- | :--- |
| [lexicon-analysis/LEXICON_ANALYSIS.md](lexicon-analysis/LEXICON_ANALYSIS.md) | 随包词典、混淆解密算法、上下文辅助包、联网同步接口与更新频率 |
| [lexicon-analysis/verify_lexicon.py](lexicon-analysis/verify_lexicon.py) | 校验随包词典哈希、`GeneralTrie` 偏移大小、记录格式与 `DecryptChar`/`16`/`32` 自检（仅标准库） |
| [lexicon-analysis/extract_lexicon.py](lexicon-analysis/extract_lexicon.py) | 还原文件名并导出 15 份 `GeneralTrie` 词典为 UTF-8 TSV/TXT（支持 `--verify-only`） |
| [lexicon-analysis/bundled-lexicon-inventory.json](lexicon-analysis/bundled-lexicon-inventory.json) | `OimeEngineResources.bundle` 33 个文件与 `acllm_context_model_mac` 15 个有效文件的大小、编码、混淆参数、哈希与更新策略 |
| [lexicon-analysis/samples/README.md](lexicon-analysis/samples/README.md) | 词表格式演示样本说明、取样规则与未收录项说明 |
| [lexicon-analysis/samples/asr_char_error_dict.tsv](lexicon-analysis/samples/asr_char_error_dict.tsv) | `asr_char_error_dict.dat` 样本（100 行） |
| [lexicon-analysis/samples/asr_modify_exempt_word.txt](lexicon-analysis/samples/asr_modify_exempt_word.txt) | `asr_modify_exempt_word.dat` 样本（20 行） |
| [lexicon-analysis/samples/asr_ngram_dict.txt](lexicon-analysis/samples/asr_ngram_dict.txt) | `asr_ngram_dict.dat` 样本（100 行） |
| [lexicon-analysis/samples/english_sys.txt](lexicon-analysis/samples/english_sys.txt) | `english_sys.dat` 样本（100 行） |
| [lexicon-analysis/samples/extension.tsv](lexicon-analysis/samples/extension.tsv) | `extension.dat` 解密样本（100 行） |
| [lexicon-analysis/samples/field.tsv](lexicon-analysis/samples/field.tsv) | `field.dat` 解密样本（100 行） |
| [lexicon-analysis/samples/follow_dict.txt](lexicon-analysis/samples/follow_dict.txt) | `follow_dict.dat` 样本（100 行） |
| [lexicon-analysis/samples/incorrect_syllable.tsv](lexicon-analysis/samples/incorrect_syllable.tsv) | `incorrect_syllable.dat` 样本（100 行） |
| [lexicon-analysis/samples/quantifier.txt](lexicon-analysis/samples/quantifier.txt) | `quantifier.dat` 样本（20 行） |
| [lexicon-analysis/samples/sys.tsv](lexicon-analysis/samples/sys.tsv) | `sys.dat` 查表解码样本（100 行：前 30 行 ASCII/数字 + 70 行多字中文） |
| [lexicon-analysis/samples/sys_big_dict.tsv](lexicon-analysis/samples/sys_big_dict.tsv) | `sys_big_dict.dat` 解密样本（100 行） |
| [lexicon-analysis/samples/sys_emailaddress.txt](lexicon-analysis/samples/sys_emailaddress.txt) | `sys_emailaddress.dat` 样本（5 行） |
| [lexicon-analysis/samples/sys_poem_gram.txt](lexicon-analysis/samples/sys_poem_gram.txt) | `sys_poem_gram.dat` 样本（100 行） |
| [lexicon-analysis/samples/sys_url.txt](lexicon-analysis/samples/sys_url.txt) | `sys_url.dat` 样本（20 行） |
| [lexicon-analysis/samples/context_aux/hzpy-utf8.txt](lexicon-analysis/samples/context_aux/hzpy-utf8.txt) | `pinyin_dict/hzpy-utf8.txt` 样本（100 行） |
| [lexicon-analysis/samples/context_aux/jieba.dict.utf8](lexicon-analysis/samples/context_aux/jieba.dict.utf8) | `cppjieba_dict/jieba.dict.utf8` 样本（100 行） |
| [lexicon-analysis/samples/context_aux/simplified2traditional.txt](lexicon-analysis/samples/context_aux/simplified2traditional.txt) | `pinyin_dict/simplified2traditional.txt` 样本（100 行） |

## diagrams/

| 文件 | 用途 |
| :--- | :--- |
| [diagrams/README.md](diagrams/README.md) | 架构图图例与重新生成命令 |
| [diagrams/doubao-asr-architecture.dot](diagrams/doubao-asr-architecture.dot) | 架构图 Graphviz 源码 |
| [diagrams/doubao-asr-architecture.png](diagrams/doubao-asr-architecture.png) | 已渲染的架构图 |

## comparison/

| 文件 | 用途 |
| :--- | :--- |
| [comparison/ARCHITECTURE_COMPARISON.md](comparison/ARCHITECTURE_COMPARISON.md) | 双模型结构差异，以及与 Seed-ASR、LiteASR 和豆包实时语音模型对比 |
| [comparison/packed-mnn-layers.json](comparison/packed-mnn-layers.json) | 专业版与通用版 `.packed` 内嵌 `.mnn` 子模型与层索引扫描记录 |
| [comparison/public-references.json](comparison/public-references.json) | 公开 `lite-whisper-large-v3-turbo` 配置摘录与论文信息 |
| [comparison/runtime-markers.json](comparison/runtime-markers.json) | 主程序中的算子、MNN 与 AcLLM 相关字符串标记 |
| [comparison/sources.json](comparison/sources.json) | LiteASR 固定提交与参考资料链接 |
