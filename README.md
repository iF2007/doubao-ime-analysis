# 豆包输入法 macOS 离线模型、词表与联网分析

> [!NOTE]
> `main` 分支记录豆包输入法 macOS `1.2.1` 的静态分析结果与本地校验/解密工具（历史版本归档在 Git Tag，如 `git checkout tags/macos_1.1.0`）。仅用于技术学习与安全研究，使用前请看[使用说明与限制](#使用说明与限制)。

## 仓库包含什么

仓库覆盖 5 部分内容，从模型解密、词典还原到联网行为和防火墙配置都有记录：

| 模块 | 目录 / 入口 | 包含什么 |
| :--- | :--- | :--- |
| 离线 ASR 模型与容器解密 | [容器与解密文档](model-analysis/CONTAINER_AND_DECRYPTION.md) · `model-analysis/` · `model-config/` | 专业版/通用版 FLUTE v3/v2 文件结构、密钥派生、`symphony` XOR 还原、配置与解包脚本 |
| 词表、混淆解密与微模型 | [词表与混淆解密](lexicon-analysis/LEXICON_ANALYSIS.md) · [文件清单 JSON](lexicon-analysis/bundled-lexicon-inventory.json) · `lexicon-analysis/` | 安装包自带词典与排序微模型、`DecryptChar`/`16`/`32` 解密工具、上下文辅助包与 4 层词表 |
| 下载地址、联网接口与防火墙 | [CDN 直链与 LuLu 规则](OFFLINE_MODEL_DOWNLOAD.md) · [在线接口与频率](lexicon-analysis/LEXICON_ANALYSIS.md#在线获取实时查询与同步接口) | 官方模型下载参数、敏感词/用户词库同步、数据上报域名分类与 LuLu 屏蔽规则 |
| 模型结构与公开方案对比 | [架构对比文档](comparison/ARCHITECTURE_COMPARISON.md) · `comparison/` · [架构图](diagrams/README.md) | 双模型配置差异、`.packed` 里的 `.mnn` 层索引、二进制标记，以及与 Seed-ASR / LiteASR / 实时语音模型对比 |
| 历史版本记录与检查脚本 | [历史版本记录](MODEL_HISTORY.md) · [文件索引](FILE_INDEX.md) · `scripts/` · [隐私说明](PRIVACY.md) | 历代模型 MD5、本机只读检查脚本（`inspect_installation.py`）与仓库一致性检查（`validate_repo.py`） |

## 核心结论

- **离线语音分专业版和通用版**：专业版的流式与非流式权重各自独立（非流式跑在 Metal 上）；通用版共用主体权重，非流式直接复用流式输出的 880 维音频特征。两套模型共用 `vad_v4.pth.pthlite`、`fbank.conf` 与 `cmvn.txt`，ASR 权重都是 MNN `.packed` 格式。
- **模型容器可纯本地解开**：FLUTE v3 用固定根种子、包内 Nonce 和 Header Size 本地算出密钥，再用 ChaCha20（Counter 1）解密目录；FLUTE v2 目录是明文；两者文件正文都用 `P[i] = C[i] ^ b"symphony"[i % 8] ^ (i & 255)` 还原，不联网也不读账号。
- **随包词典有路径混淆和部分字符串混淆**：`OimeEngineResources.bundle` 没有 FLUTE/ChaCha20/AES 这类容器加密，但用一张 30 项的「12 位十六进制文件名 ↔ 真实文件名」映射表隐藏了文件名；其中 3 份 `GeneralTrie` 以及多类用户/云端词典的正文用了 `OimeEngine` 的循环移位异或（`DecryptChar16` / `DecryptChar`）。`sys.dat` 是明文 `c2id` ID 查表，其余 11 份 `GeneralTrie` 键和值都是明文。个人语音库 `ASRContext/context.db` 链接了 `sqlcipher`（运行时从钥匙串读取 `context_db_device_secret`）。
- **在线更新与本地数据**：公共云端词典目前只注册了敏感词 `sensitive_word.dat`（`/api/v2/cloud_dict/pull`）；敏感词检查、用户词典与常用语同步都默认每 2 小时跑一次，语音上下文数据库默认 30 天清理。
- **下载完可彻底断网**：在 LuLu 里只放行 `effect.snssdk.com:443` 和 `*.byteeffecttos.com:443` 就能下载全部离线包；下载完全部设为 **Block**，离线语音转写和键盘输入仍正常使用。

## 1.2.1 模型与词表总览

| 属性 | 专业版（`acllm_pro_model_mac`） | 通用版（`acllm_general_model_mac`） | 上下文辅助（`acllm_context_model_mac`） | 随包词典（`OimeEngineResources.bundle`） |
| :--- | :--- | :--- | :--- | :--- |
| 版本与标签 | `1.5` · `LiteASRP_v1.2.0_7` | `1.8` · `LiteASRm_v1.0.1_5` | `1.1` | 随客户端 `1.2.1`（`1020102`）提供 |
| 源包 / 资源大小 | 1,487,023,817 B（约 1.48 GB） | 463,455,256 B（约 463 MB） | 108,300,553 B（ZIP；有效解压 175.98 MB） | 161,437,860 B（161.44 MB，33 个文件） |
| MD5 / 哈希 | `4f19c90670291b502a4dd34b936e5f2f` | `a6846b0a91ac8a9579468e252c1da2e5` | `32c387bc13445d1b020077c168c0d2c9` | 逐文件哈希见[文件清单 JSON](lexicon-analysis/bundled-lexicon-inventory.json) |
| 容器与格式 | FLUTE v3（343 B 头，6 个文件） | FLUTE v2（331 B 头，6 个文件） | 未加密 ZIP（15 个有效文件：NER / jieba / 拼音） | `GeneralTrie`（15）、定制头（6）、OpenCC（4）、微模型（8） |
| 混淆与加密 | ChaCha20 目录 + `symphony` XOR 正文 | 明文目录 + `symphony` XOR 正文 | 无加密（`ner_model/*.convert` 为 `#mdl#2#` 剪枝权重） | 30 项文件名映射；3 份（67.12 MB）`DecryptChar16`，其余明文或定制二进制 |
| 用途与特点 | 独立权重；非流式跑在 Metal | 共用主体权重；复用 880 维特征 | 离线语音实体识别与上下文纠错 | 键盘词典、轻量 ASR 纠错/N-gram、本地默认敏感词库 |
| 校验 / 解密脚本 | [verify_container.py](model-analysis/verify_container.py) · [extract_model.py](model-analysis/extract_model.py) | [verify_container.py](model-analysis/verify_container.py) · [extract_model.py](model-analysis/extract_model.py) | 直接解压并核对 MD5 | [verify_lexicon.py](lexicon-analysis/verify_lexicon.py) · [extract_lexicon.py](lexicon-analysis/extract_lexicon.py) |
| 报告与明细 | [校验](model-analysis/container-verify-pro.json) · [解包](model-analysis/extraction-report-pro.json) | [校验](model-analysis/container-verify-general.json) · [解包](model-analysis/extraction-report-general.json) | [分析](lexicon-analysis/LEXICON_ANALYSIS.md) · [JSON](lexicon-analysis/bundled-lexicon-inventory.json) | [分析](lexicon-analysis/LEXICON_ANALYSIS.md) · [JSON](lexicon-analysis/bundled-lexicon-inventory.json) |

## 模型演进概览

只保留最近 5 代模型（连续没换模型的客户端合并为区间）；完整历史 MD5 和客户端对应关系见[历史版本记录](MODEL_HISTORY.md)。

| 客户端范围 | 包含的模型 | 容器与格式 | 主要变化 |
| :--- | :--- | :--- | :--- |
| `1.1.1` – `1.2.1`（当前） | 专业版 `1.5` + 通用版 `1.8` + 上下文 `1.1` | FLUTE v3 / v2（6 文件）· MNN `.packed` + VAD `.pthlite` | 单模型拆成两套；改用 MNN `.packed`；新增 `TailVadProbeActor`、`rag_words` 与 18.5 s 分段上限 |
| `1.1.0`（[`macos_1.1.0`](https://github.com/iF2007/doubao-ime-analysis/tree/macos_1.1.0)） | 单主模型 `1.8` + 上下文 `1.1` | FLUTE v3（20 文件）· Panther Lite `.pthlite` | 初版离线架构；28 层非流式解码，含 `non_s_draft.pthlite` 与 `model_md5s.txt` |

## 模型架构图

下图根据 [专业版配置](model-config/pro-config.yaml)、[通用版配置](model-config/general-config.yaml) 和 `.packed` 内部图结构绘制，展示 VAD、尾静音快速检测、流式实时识别，以及专业版独立权重和通用版共用主体权重的区别。

![豆包输入法 1.2.1 离线语音识别架构](diagrams/doubao-asr-architecture.png)

[查看原图](diagrams/doubao-asr-architecture.png) · [Graphviz 源码](diagrams/doubao-asr-architecture.dot) · [图例与重新生成步骤](diagrams/README.md)

## 复现校验、解密与提取

仓库不含源包、权重或词典原文件；运行前先在本地安装豆包输入法并按需下载离线语音模型。ASR 脚本支持 `1.2.1` 双模型和 `1.1.0` 旧版；词表脚本只用 Python 标准库。

### 1. 安装依赖（仅 ASR 脚本需要）

```sh
python3 -m pip install -r requirements.txt
```

### 2. 离线 ASR 模型校验与解包

```sh
# 校验（确认输出包含 "candidate_verified": true 和 "payload_xor_verified": true）
python3 model-analysis/verify_container.py --all        # 本机全部已下载模型
python3 model-analysis/verify_container.py              # 当前启用的模型
python3 model-analysis/verify_container.py \
  --model "$HOME/Library/Application Support/DoubaoIme/ASRModel/versions/acllm_pro_model_mac/1_5_4f19c90670291b502a4dd34b936e5f2f/asr_model.model"

# 按 4 MiB 分块解包（默认输出 .local-data/extracted-<variant>/；专业版约 1.5 GB，通用版约 500 MB）
python3 model-analysis/extract_model.py --all
python3 model-analysis/extract_model.py
python3 model-analysis/extract_model.py --all --verify-only  # 只校验不写盘
```

### 3. 随包词典校验、解密与提取

```sh
# 自检与目录/单文件校验（确认 "self_test_passed": true 和 "all_verified": true）
python3 lexicon-analysis/verify_lexicon.py --self-test
python3 lexicon-analysis/verify_lexicon.py
python3 lexicon-analysis/verify_lexicon.py \
  --file "$HOME/Library/Application Support/DoubaoIme/EngineUserIndependent/sensitive_word.dat"

# 还原文件名、解密 DecryptChar16 正文并导出全部 15 份 GeneralTrie（默认 .local-data/extracted-lexicon/，共 2,769,372 条）
python3 lexicon-analysis/extract_lexicon.py
python3 lexicon-analysis/extract_lexicon.py --only sys_big_dict.dat,field.dat,extension.dat
python3 lexicon-analysis/extract_lexicon.py --verify-only
```

## 分析环境

完整信息见 [environment.json](environment.json)。

| 项目 | 详情 |
| :--- | :--- |
| 目标应用 | 豆包输入法 macOS `1.2.1`（Build `1`，Wave `1.2.1.2`，Build Number `1020102`） |
| 主程序 SHA-256 | `f10720264429d1e44dd87b88fa03925f364ae9c48ba3f1f7fdeff519aafad5f2` |
| 模型校验环境 | macOS 27.2.1 (`26B131`) · MacBook Air Apple M5 (16 GB) · Python 3.12.12 |
| 安装包与词表扫描 | `DoubaoImeInstaller_v1020102_release_20261223_173313_9baf16f6.zip` 与 CDN `acllm_context_model_mac` `1.1`（2026-12-23 / 2026-12-25，Linux Python 3.12.16 只读分析） |
| 运行依赖 | ASR 脚本：`numpy==2.3.5` · `pycryptodome==3.23.0`；词表脚本：仅标准库 |

## 使用说明与限制

详情见[收录范围、隐私与使用限制](PRIVACY.md)。

- 只公开分析文档、配置结构和校验/解密脚本，不提供模型权重、加密源包、词典文件或应用二进制。
- 与官方无关；不要用于商业集成、绕过授权、批量抓取 CDN 或违反法律及原软件条款的用途。
- 文中商标与协议归原权利人所有；如有问题请通过 Issue 联系，确认后处理。
