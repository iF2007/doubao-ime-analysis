# 豆包输入法 macOS 离线模型、词表与联网分析

> [!NOTE]
> `main` 分支记录豆包输入法 macOS `1.2.1` 的静态分析结果与本地验证/解密工具（历史归档于 Git Tag，如 `git checkout tags/macos_1.1.0`）。仅用于技术学习与安全研究，使用前见[合规与使用边界](#合规与使用边界)。

## 仓库包含什么

本仓库覆盖客户端离线推理、词典混淆解密、联网行为与防火墙审计、公开架构对比及版本台账 5 个方面：

| 分析模块 | 目录 / 入口 | 关键内容 |
| :--- | :--- | :--- |
| 离线 ASR 模型与容器解密 | [容器与解密文档](model-analysis/CONTAINER_AND_DECRYPTION.md) · `model-analysis/` · `model-config/` | 专业版/通用版 FLUTE v3/v2 布局、密钥派生、`symphony` XOR、配置与解包工具 |
| 词表、混淆解密与微模型 | [词表与混淆解密](lexicon-analysis/LEXICON_ANALYSIS.md) · [清单 JSON](lexicon-analysis/bundled-lexicon-inventory.json) · `lexicon-analysis/` | 随包词典与排序微模型、`DecryptChar`/`16`/`32` 还原工具、上下文辅助包与 4 层词表 |
| 下载协议、联网同步与防火墙 | [CDN 直链与 LuLu 规则](OFFLINE_MODEL_DOWNLOAD.md) · [在线接口与频率](lexicon-analysis/LEXICON_ANALYSIS.md#在线获取实时查询与同步接口) | 官方下载调度参数、敏感词/用户词库同步、遥测域名分类与全阻断审计 |
| 模型结构与公开方案对比 | [架构对比文档](comparison/ARCHITECTURE_COMPARISON.md) · `comparison/` · [架构图](diagrams/README.md) | 双模型配置与 `.mnn` 层索引、运行时标记，以及与 Seed-ASR / LiteASR / 实时语音对照 |
| 版本台账与维护门禁 | [版本演进台账](MODEL_HISTORY.md) · [文件索引](FILE_INDEX.md) · `scripts/` · [隐私说明](PRIVACY.md) | 历代模型 MD5 映射、只读安装盘点与一致性门禁脚本、维护规范（[AGENTS.md](AGENTS.md)） |

## 核心结论

- **双模型离线 ASR**：专业版拆分为独立流式/非流式权重（非流式运行于 Metal），通用版共享骨干并复用流式输出的 880 维音频特征；两套共用 `vad_v4.pth.pthlite`、`fbank.conf` 与 `cmvn.txt`，ASR 权重均为 MNN `.packed`。
- **模型容器可本地还原**：FLUTE v3 使用固定根种子、包内 Nonce 与 Header Size 本地派生密钥并用 ChaCha20（Counter 1）解目录；FLUTE v2 目录明文；两者正文均按 `P[i] = C[i] ^ b"symphony"[i % 8] ^ (i & 255)` 还原，不联网也不读取账号。
- **词表混淆与加密边界**：随包 `OimeEngineResources.bundle` 无容器级加密，但以 30 项 12 位十六进制表混淆文件名；3 份 `GeneralTrie` 与多类用户/云端词典使用 `OimeEngine` 按位旋移异或（`DecryptChar16` / `DecryptChar`），`sys.dat` 为明文 `c2id` 查表，其余 11 份 `GeneralTrie` 键/值为明文。个人语音库 `ASRContext/context.db` 链接 `sqlcipher`（运行时读取钥匙串 `context_db_device_secret`）。
- **在线更新与隐私边界**：公共云端词典仅注册敏感词 `sensitive_word.dat`（`/api/v2/cloud_dict/pull`）；敏感词检查、用户词典与常用语同步均默认 2 小时调度，语音上下文 DB 默认 30 天清理。
- **可全离线运行**：在 LuLu 仅放行 `effect.snssdk.com:443` 与 `*.byteeffecttos.com:443` 即可下载全部离线包；下载完成后全部 **Block**，离线语音转写与键盘输入仍正常。

## 1.2.1 核心资产与解密总览

| 属性 | 专业版（`acllm_pro_model_mac`） | 通用版（`acllm_general_model_mac`） | 上下文辅助（`acllm_context_model_mac`） | 随包词典（`OimeEngineResources.bundle`） |
| :--- | :--- | :--- | :--- | :--- |
| 版本与配置标签 | `1.5` · `LiteASRP_v1.2.0_7` | `1.8` · `LiteASRm_v1.0.1_5` | `1.1` | 随客户端 `1.2.1`（`1020102`）发版 |
| 源包 / 资源大小 | 1,487,023,817 B（约 1.48 GB） | 463,455,256 B（约 463 MB） | 108,300,553 B（ZIP；有效解压 175.98 MB） | 161,437,860 B（161.44 MB，33 个文件） |
| 源包 MD5 / 摘要 | `4f19c90670291b502a4dd34b936e5f2f` | `a6846b0a91ac8a9579468e252c1da2e5` | `32c387bc13445d1b020077c168c0d2c9` | 逐文件哈希见[词表清单 JSON](lexicon-analysis/bundled-lexicon-inventory.json) |
| 容器与格式 | FLUTE v3（343 B Header，6 文件） | FLUTE v2（331 B Header，6 文件） | 未加密 ZIP（15 个有效文件：NER / jieba / 拼音） | `GeneralTrie`（15）、定制头（6）、OpenCC（4）、微模型（8） |
| 混淆与加密 | ChaCha20 目录 + `symphony` XOR 正文 | 明文目录 + `symphony` XOR 正文 | 无加密（`ner_model/*.convert` 为 `#mdl#2#` 剪枝权重） | 30 项路径混淆；3 份（67.12 MB）`DecryptChar16`，其余明文/定制二进制 |
| 策略与用途 | 独立权重；非流式 Metal | 共享骨干；复用 880 维特征 | 离线语音实体标注与上下文纠错 | 键盘词典、轻量 ASR 纠错/N-gram、敏感词兜底 |
| 校验 / 解密工具 | [verify_container.py](model-analysis/verify_container.py) · [extract_model.py](model-analysis/extract_model.py) | [verify_container.py](model-analysis/verify_container.py) · [extract_model.py](model-analysis/extract_model.py) | 解压校验 MD5 | [verify_lexicon.py](lexicon-analysis/verify_lexicon.py) · [extract_lexicon.py](lexicon-analysis/extract_lexicon.py) |
| 报告与明细 | [校验](model-analysis/container-verify-pro.json) · [解包](model-analysis/extraction-report-pro.json) | [校验](model-analysis/container-verify-general.json) · [解包](model-analysis/extraction-report-general.json) | [分析](lexicon-analysis/LEXICON_ANALYSIS.md) · [JSON](lexicon-analysis/bundled-lexicon-inventory.json) | [分析](lexicon-analysis/LEXICON_ANALYSIS.md) · [JSON](lexicon-analysis/bundled-lexicon-inventory.json) |

## 模型演进概览

仅保留最近 5 个模型代次（连续无模型变更的客户端合并为区间）；完整历史 MD5 与客户端映射见[版本演进台账](MODEL_HISTORY.md)。

| 客户端范围 | 模型阵容 | 容器与推理格式 | 核心变更 |
| :--- | :--- | :--- | :--- |
| `1.1.1` – `1.2.1`（当前） | 专业版 `1.5` + 通用版 `1.8` + 上下文 `1.1` | FLUTE v3 / v2（6 文件）· MNN `.packed` + VAD `.pthlite` | 单模型拆分为双模型；迁移至 MNN `.packed`；新增 `TailVadProbeActor`、`rag_words` 与 18.5 s 分段上限 |
| `1.1.0`（[`macos_1.1.0`](https://github.com/iF2007/doubao-ime-analysis/tree/macos_1.1.0)） | 单主模型 `1.8` + 上下文 `1.1` | FLUTE v3（20 文件）· Panther Lite `.pthlite` | 初始离线架构；28 层非流式解码，含 `non_s_draft.pthlite` 与 `model_md5s.txt` |

## 模型架构图

下图基于 [专业版配置](model-config/pro-config.yaml)、[通用版配置](model-config/general-config.yaml) 及 `.packed` 内部图结构绘制，展示 VAD 与尾静音快检、流式实时路径，以及专业版独立权重与通用版共享骨干的差异。

![豆包输入法 1.2.1 离线语音识别架构](diagrams/doubao-asr-architecture.png)

[查看原图](diagrams/doubao-asr-architecture.png) · [Graphviz 源码](diagrams/doubao-asr-architecture.dot) · [说明与重新渲染](diagrams/README.md)

## 复现校验、解密与提取

仓库不含源包、权重或词典本体；运行前先在本地安装豆包输入法并按需下载离线语音模型。ASR 工具支持 `1.2.1` 双模型及 `1.1.0` 旧版；词表工具仅依赖 Python 标准库。

### 1. 安装依赖（仅 ASR 脚本需要）

```sh
python3 -m pip install -r requirements.txt
```

### 2. 离线 ASR 模型容器校验与提取

```sh
# 校验（确认输出含 "candidate_verified": true 与 "payload_xor_verified": true）
python3 model-analysis/verify_container.py --all        # 本机全部已下载模型
python3 model-analysis/verify_container.py              # 当前激活模型
python3 model-analysis/verify_container.py \
  --model "$HOME/Library/Application Support/DoubaoIme/ASRModel/versions/acllm_pro_model_mac/1_5_4f19c90670291b502a4dd34b936e5f2f/asr_model.model"

# 4 MiB 流式提取（默认输出 .local-data/extracted-<variant>/；专业版约 1.5 GB，通用版约 500 MB）
python3 model-analysis/extract_model.py --all
python3 model-analysis/extract_model.py
python3 model-analysis/extract_model.py --all --verify-only  # 不写盘逐字节校验
```

### 3. 随包词典校验、解密与提取

```sh
# 往返自检与目录/单文件校验（确认 "self_test_passed": true 与 "all_verified": true）
python3 lexicon-analysis/verify_lexicon.py --self-test
python3 lexicon-analysis/verify_lexicon.py
python3 lexicon-analysis/verify_lexicon.py \
  --file "$HOME/Library/Application Support/DoubaoIme/EngineUserIndependent/sensitive_word.dat"

# 还原文件名、解密 DecryptChar16 正文并提取全部 15 份 GeneralTrie（默认 .local-data/extracted-lexicon/，共 2,769,372 条）
python3 lexicon-analysis/extract_lexicon.py
python3 lexicon-analysis/extract_lexicon.py --only sys_big_dict.dat,field.dat,extension.dat
python3 lexicon-analysis/extract_lexicon.py --verify-only
```

## 分析环境

完整元数据见 [environment.json](environment.json)。

| 项目 | 详情 |
| :--- | :--- |
| 目标应用 | 豆包输入法 macOS `1.2.1`（Build `1`，Wave `1.2.1.2`，Build Number `1020102`） |
| 主程序 SHA-256 | `f10720264429d1e44dd87b88fa03925f364ae9c48ba3f1f7fdeff519aafad5f2` |
| 模型校验环境 | macOS 27.2.1 (`26B131`) · MacBook Air Apple M5 (16 GB) · Python 3.12.12 |
| 安装包与词表扫描 | `DoubaoImeInstaller_v1020102_release_20261223_173313_9baf16f6.zip` 与 CDN `acllm_context_model_mac` `1.1`（2026-12-23 / 2026-12-25，Linux Python 3.12.16 只读分析） |
| 运行依赖 | ASR 脚本：`numpy==2.3.5` · `pycryptodome==3.23.0`；词表脚本：仅标准库 |

## 合规与使用边界

详情见[发布范围、隐私与合规声明](PRIVACY.md)。

- 仅公开分析文档、配置结构与验证/解密脚本，不分发模型权重、加密源包、词典本体或应用二进制。
- 不代表官方立场；严禁用于商业集成、绕过授权、批量抓取 CDN 或违反适用法律及原软件条款的行为。
- 文中商标与协议归原权利人所有；如有异议请通过 Issue 联系，核实后处理。
