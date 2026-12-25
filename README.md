# 豆包输入法 macOS 离线语音模型与词表分析

> [!NOTE]
> `main` 分支记录豆包输入法 macOS `1.2.1` 的静态分析结果与验证工具。旧版归档在 Git Tag（例如 `git checkout tags/macos_1.1.0`）。本项目仅用于技术学习以及安全与架构研究，使用前请先阅读[合规与使用边界](#合规与使用边界)。

## 核心结论

豆包输入法 macOS `1.2.1` 包含专业版（1.48 GB）和通用版（463 MB）两套离线 ASR 模型、108 MB 上下文辅助词典包，以及安装包随附的 161.44 MB 键盘与轻量 ASR 词典（`OimeEngineResources.bundle`，敏感词支持云端覆盖）。

- 每套 ASR 模型只包含 6 个内部文件：ASR 权重采用 MNN 格式，打包在 `stream.packed` 与 `nonstream.packed`（通用版为 `no_stream.packed`）中；VAD 网络继续使用 `vad_v4.pth.pthlite`。两套模型的 VAD 网络、fbank 参数与 CMVN 矩阵完全一致。
- 专业版与通用版在权重复用上分工明确：专业版将流式与非流式权重完全拆分（`share_weight: false`），非流式独立提取特征并运行于 Apple Metal；通用版共享骨干权重（`share_weight: true`），非流式直接复用流式输出的 880 维音频特征，体积不到专业版的三分之一。
- 离线 ASR 模型容器使用本地可还原混淆：专业版为 FLUTE v3（固定 32 字节根种子 + Nonce + Header Size 本地派生密钥，ChaCha20 Counter 1 解密目录表），通用版为 FLUTE v2（目录表偏移 21 字节起明文）；两者内部文件正文均使用 `P[i] = C[i] ^ b"symphony"[i % 8] ^ (i & 255)` 还原。
- 随包词典（`OimeEngineResources.bundle`）无容器级 ChaCha20/AES 加密，但采用 30 项「12 位十六进制文件名 ↔ 逻辑名」映射表混淆路径；其中 `sys_big_dict.dat`、`field.dat`、`extension.dat`（共 67.12 MB / 1,459,713 条词条）与多类用户/云端词典使用 `OimeEngine` 旋移异或混淆正文（`DecryptChar16`: `rol16(u, 7) ^ 0x65C9`；`DecryptChar`: `rol8(c, 3) ^ 0xA5`）。`sys.dat` 为明文字符-音节 ID 查表，其余 11 份 `GeneralTrie` 词典键/值为明文。个人语音上下文数据库 `ASRContext/context.db` 链接 `sqlcipher`（运行时读取钥匙串 `context_db_device_secret`）。
- 官方离线包托管在 `byteeffecttos.com` CDN。在 LuLu 防火墙中仅放行 `effect.snssdk.com:443` 和 `*.byteeffecttos.com:443` 即可下载模型；下载完成后，断网状态下本地离线转写仍然正常。

## 1.2.1 模型与词表清单

下表对齐列出豆包输入法 macOS `1.2.1` 离线语音模型与词表资源的封装格式、混淆/加密方式、还原工具及报告入口。

| 属性 | 专业版（`acllm_pro_model_mac`） | 通用版（`acllm_general_model_mac`） | 上下文辅助（`acllm_context_model_mac`） | 随包词典（`OimeEngineResources.bundle`） |
| :--- | :--- | :--- | :--- | :--- |
| 版本与配置标签 | `1.5` · `LiteASRP_v1.2.0_7` | `1.8` · `LiteASRm_v1.0.1_5` | `1.1` | 随客户端 `1.2.1`（`1020102`）发版 |
| 源包 / 资源大小 | 1,487,023,817 B（约 1.48 GB） | 463,455,256 B（约 463 MB） | 108,300,553 B（约 108 MB ZIP；解压有效 175.98 MB） | 161,437,860 B（约 161.44 MB，33 个文件） |
| 源包 MD5 / 组件哈希 | `4f19c90670291b502a4dd34b936e5f2f` | `a6846b0a91ac8a9579468e252c1da2e5` | `32c387bc13445d1b020077c168c0d2c9` | 逐文件哈希见[词表清单 JSON](lexicon-analysis/bundled-lexicon-inventory.json) |
| 容器与格式 | FLUTE v3（343 B Header，6 个文件） | FLUTE v2（331 B Header，6 个文件） | 未加密 ZIP（15 个有效文件：NER / jieba / 拼音） | `GeneralTrie`（15）、定制头 Trie（6）、OpenCC MARISA（4）、微模型（8） |
| 混淆与加密方式 | 目录表 ChaCha20（本地派生密钥）；正文 `symphony` 相对偏移 XOR | 目录表明文；正文 `symphony` 相对偏移 XOR | 无加密（`ner_model/*.convert` 为 `#mdl#2#` 剪枝权重） | 30 项 12 位十六进制文件名映射；3 份 `GeneralTrie`（67.12 MB）正文经 `DecryptChar16` 旋移异或，其余明文或定制二进制 |
| 策略与用途 | 流式与非流式独立权重；非流式运行于 Metal | 共享骨干权重；复用 880 维音频特征 | 离线语音上下文纠错与实体标注 | 键盘输入法、轻量 ASR 纠错/N-gram、敏感词兜底（支持云端覆盖） |
| 校验 / 解密脚本 | [verify_container.py](model-analysis/verify_container.py) · [extract_model.py](model-analysis/extract_model.py) | [verify_container.py](model-analysis/verify_container.py) · [extract_model.py](model-analysis/extract_model.py) | 直接解压校验 MD5 | [verify_lexicon.py](lexicon-analysis/verify_lexicon.py) · [extract_lexicon.py](lexicon-analysis/extract_lexicon.py) |
| 分析文档与报告 | [容器校验](model-analysis/container-verify-pro.json) · [解包清单](model-analysis/extraction-report-pro.json) | [容器校验](model-analysis/container-verify-general.json) · [解包清单](model-analysis/extraction-report-general.json) | [词表分析](lexicon-analysis/LEXICON_ANALYSIS.md) · [清单 JSON](lexicon-analysis/bundled-lexicon-inventory.json) | [词表分析](lexicon-analysis/LEXICON_ANALYSIS.md) · [清单 JSON](lexicon-analysis/bundled-lexicon-inventory.json) |

## 模型演进概览

仅保留最近 5 个模型代次（连续无模型变更的客户端合并为区间）；完整体积、历史 MD5 分表与客户端映射见[离线模型演进与版本台账](MODEL_HISTORY.md)。

| 客户端范围 | 模型阵容 | 容器与推理格式 | 核心变更 |
| :--- | :--- | :--- | :--- |
| `1.1.1` – `1.2.1`（当前） | 专业版 `1.5` + 通用版 `1.8` + 上下文 `1.1` | FLUTE v3 / v2（6 文件）· MNN `.packed` + VAD `.pthlite` | 单模型拆分为双模型；迁移至 MNN `.packed`；新增 `TailVadProbeActor`、`rag_words` 与 18.5 s 分段上限 |
| `1.1.0`（[`macos_1.1.0`](https://github.com/iF2007/doubao-ime-analysis/tree/macos_1.1.0)） | 单主模型 `1.8` + 上下文 `1.1` | FLUTE v3（20 文件）· Panther Lite `.pthlite` | 初始离线架构；28 层非流式解码，含 `non_s_draft.pthlite` 与 `model_md5s.txt` |

## 文档导航

下列文档分别记录模型演进、容器与词表解密、网络规则和模型结构分析。

- [离线模型演进与版本台账](MODEL_HISTORY.md)：历代模型变更总览、分模型线历史 MD5 台账与客户端版本映射。
- [FLUTE 容器格式、密钥派生与内部文件清单](model-analysis/CONTAINER_AND_DECRYPTION.md)：FLUTE v2 与 v3 二进制布局、密钥派生步骤、XOR 还原算法和全部内部文件哈希。
- [词表组成、混淆解密与在线更新分析](lexicon-analysis/LEXICON_ANALYSIS.md)：安装包随附词典明细、`DecryptChar` / `DecryptChar16` / `DecryptChar32` 旋移异或算法、上下文辅助包、在线拉取与同步接口及更新频率。
- [离线模型直链与 LuLu 防火墙配置](OFFLINE_MODEL_DOWNLOAD.md)：官方 CDN 下载直链、客户端调度接口参数以及最小放行和阻断规则。
- [双模型与公开语音模型架构对比](comparison/ARCHITECTURE_COMPARISON.md)：专业版与通用版的配置差异，以及与 Seed-ASR、LiteASR 和实时语音模型的对比。
- [仓库文件索引](FILE_INDEX.md) · [发布范围、隐私与合规声明](PRIVACY.md) · [架构图说明与渲染方法](diagrams/README.md)

## 模型架构图

下图基于 [专业版配置](model-config/pro-config.yaml)、[通用版配置](model-config/general-config.yaml) 以及 `.packed` 内部图结构绘制，展示 VAD 与尾静音快检、流式实时路径，以及专业版独立权重与通用版共享骨干的差异。

![豆包输入法 1.2.1 离线语音识别架构](diagrams/doubao-asr-architecture.png)

[查看架构图原图](diagrams/doubao-asr-architecture.png) · [Graphviz 源码](diagrams/doubao-asr-architecture.dot) · [架构图说明与重新渲染步骤](diagrams/README.md)

## 复现校验、解密与提取

仓库不提供模型源包、权重或词典本体。运行下列命令前，先在本地安装豆包输入法并下载离线语音模型。ASR 模型工具支持 `1.2.1` 专业版、通用版和 `1.1.0` 旧版模型；词表工具仅依赖 Python 标准库，支持 `1.2.1` 随包 `OimeEngineResources.bundle` 及单文件检查。

### 1. 安装依赖（仅 ASR 模型脚本需要）

```sh
python3 -m pip install -r requirements.txt
```

### 2. 校验与提取离线 ASR 模型

1. 校验容器头、目录解密与 XOR 掩码：

   ```sh
   python3 model-analysis/verify_container.py --all        # 本机全部已下载模型
   python3 model-analysis/verify_container.py              # 当前激活模型（读取 offline_model_active_layout.json）
   python3 model-analysis/verify_container.py \
     --model "$HOME/Library/Application Support/DoubaoIme/ASRModel/versions/acllm_pro_model_mac/1_5_4f19c90670291b502a4dd34b936e5f2f/asr_model.model"
   ```

   确认 JSON 输出包含 `"candidate_verified": true` 和 `"payload_xor_verified": true`。

2. 以 4 MiB 分块流式提取内部文件并回读校验（默认输出到 `.local-data/extracted-<variant>/`，专业版需约 1.5 GB、通用版需约 500 MB）：

   ```sh
   python3 model-analysis/extract_model.py --all               # 提取全部模型
   python3 model-analysis/extract_model.py                     # 只提取当前激活模型
   python3 model-analysis/extract_model.py --all --verify-only # 逐字节校验已提取目录，不写盘
   ```

   提取完成后会生成 `extraction-report.json`，并在末尾打印 `Verified all 6 files ... against decrypted source payloads.`。

### 3. 校验、解密与提取随包词典

1. 运行 `DecryptChar` / `DecryptChar16` / `DecryptChar32` 往返自检，并校验本机随包词典目录、哈希、`GeneralTrie` 边界与记录流：

   ```sh
   python3 lexicon-analysis/verify_lexicon.py --self-test
   python3 lexicon-analysis/verify_lexicon.py
   python3 lexicon-analysis/verify_lexicon.py \
     --file "$HOME/Library/Application Support/DoubaoIme/EngineUserIndependent/sensitive_word.dat"
   ```

   确认 `--self-test` 输出 `"self_test_passed": true`，完整目录校验输出 `"all_verified": true`。

2. 还原逻辑文件名、解密 `DecryptChar16` 正文并提取全部 15 份 `GeneralTrie` 词典为 UTF-8 TSV/TXT（默认输出到 `.local-data/extracted-lexicon/`，共 2,769,372 条记录）：

   ```sh
   python3 lexicon-analysis/extract_lexicon.py
   python3 lexicon-analysis/extract_lexicon.py --only sys_big_dict.dat,field.dat,extension.dat
   python3 lexicon-analysis/extract_lexicon.py --verify-only
   ```

   提取完成后会在目标目录生成 `extraction-report.json`，并在末尾打印 `Extracted 15 GeneralTrie dictionaries (2769372 records) ...`。

## 目录结构

下表列出仓库顶层目录分工；完整文件列表见[仓库文件索引](FILE_INDEX.md)。

| 路径 | 职责 |
| :--- | :--- |
| 根目录 | 入口文档、模型演进台账、下载与防火墙指南、维护规范、`environment.json` 与依赖清单 |
| `scripts/` | 本机安装盘点与仓库一致性门禁脚本 |
| `model-analysis/` | FLUTE v2 / v3 验证解包脚本、根种子与校验报告 |
| `model-config/` | 专业版与通用版配置及 fbank 参数 |
| `lexicon-analysis/` | 词表混淆解密/验证脚本、分析文档、清单元数据与在线更新策略 |
| `diagrams/` | 架构图与 Graphviz 源码 |
| `comparison/` | 模型结构对比、运行时标记与公开资料索引 |

## 分析环境

下表记录本次静态分析所核对的目标应用指纹与本地验证环境，完整信息见 [environment.json](environment.json)。

| 项目 | 详情 |
| :--- | :--- |
| 目标应用 | 豆包输入法 macOS `1.2.1`（Build `1`，Wave `1.2.1.2`，Build Number `1020102`） |
| 主程序 SHA-256 | `f10720264429d1e44dd87b88fa03925f364ae9c48ba3f1f7fdeff519aafad5f2` |
| 模型校验环境 | macOS 27.2.1 (`26B131`) · MacBook Air Apple M5 (16 GB) · Python 3.12.12 |
| 安装包扫描来源 | `DoubaoImeInstaller_v1020102_release_20261223_173313_9baf16f6.zip`（2026-12-23，Linux Python 3.12.16 只读扫描） |
| 词表扫描来源 | 同源安装包与官方 CDN `acllm_context_model_mac` `1.1`（2026-12-25，Linux 只读静态分析） |
| 运行依赖 | ASR 脚本：`numpy==2.3.5` · `pycryptodome==3.23.0`；词表脚本：仅 Python 标准库 |

## 合规与使用边界

以下条款约定本仓库的分析范围与使用约束，详情见[发布范围、隐私与合规声明](PRIVACY.md)。

- 本仓库只记录本地客户端、离线语音模型和词表的技术结构分析，不代表官方立场，也不构成法律或安全背书。
- 仓库只公开分析文档、配置结构与验证/解密脚本，不提供、不镜像也不二次分发模型权重、加密源包、词典本体或应用程序二进制。
- 请勿将仓库内容用于商业集成、绕过授权限制、批量抓取官方 CDN、篡改软件或任何违反适用法律和原软件服务条款的行为。使用方需自行承担合规责任。
- 文中提及的商标、产品名称和协议结构归原权利人所有。如果权利方认为仓库存在侵权或不当内容，请通过 Issue 联系，我们核实后会及时处理或移除。
