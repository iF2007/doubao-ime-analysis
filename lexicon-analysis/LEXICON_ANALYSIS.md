# 1.2.1 词表组成、混淆解密与在线更新分析

本文档记录豆包输入法 macOS `1.2.1`（Build Number `1020102`）中全部词表、词典与语言模型的静态分析结果：包内自带什么、怎么混淆和解密、存放与加载到哪里、有哪些在线拉取或同步接口、更新频率是多少。完整逐文件 SHA-256、MD5、编码方式、混淆参数与头部字段见[词表与辅助资源清单](bundled-lexicon-inventory.json)；复现命令见[复现校验、解密与提取](../README.md#复现校验解密与提取)。

## 核心结论

- 词表分成 4 层，各管各的：安装包自带键盘输入法与轻量 ASR 词典（`OimeEngineResources.bundle`，33 个文件、约 161.44 MB）；离线语音另行下载上下文辅助包（`acllm_context_model_mac`，108.30 MB ZIP，解压后有效内容约 175.98 MB）；公共词典支持在线增量更新，目前只注册了敏感词表 `sensitive_word.dat`；个人词库、常用语与语音纠错记录留在本地并按账号同步。
- 随包词典没有 FLUTE/ChaCha20/AES 容器级加密，但存在两层轻量混淆：一是 30 项「逻辑名 ↔ 12 位十六进制文件名」映射表混淆路径；二是 `sys_big_dict.dat`、`field.dat`、`extension.dat`（合计 **67,117,600 B / 67.12 MB**，占全包 41.6%）以及多类用户/云端词典使用 `OimeEngine` 的按位旋移异或（`DecryptChar16`、`DecryptChar`）混淆正文字符串。`sys.dat` 采用明文字符-音节 ID 查表，其余 11 份 `GeneralTrie` 键/值均为明文。
- 仓库提供纯标准库工具 [verify_lexicon.py](verify_lexicon.py) 与 [extract_lexicon.py](extract_lexicon.py)（与 [model-analysis/](../model-analysis/) 对齐）：可校验全包哈希、`GeneralTrie` 边界与记录流，还原逻辑文件名并解出全部 15 份 `GeneralTrie` 词典（**2,769,372 条记录**）。
- 随包词典不解压、不拷贝，直接由 `OimeEngine.engineSystemDictPath` 定位并在原处通过 `mmap` / `madvise` 只读映射。
- 在线公共词典拉取走 `https://ime.doubao.com/api/v2/cloud_dict/pull`，默认每 **2 小时**检查一次（可被 `is.snssdk.com/service/settings/v3/` 下发的 `cloud_dict_check_interval` 秒数覆盖），在拼音、英文、五笔或笔画引擎结束输入（`OnFinishInput`）后顺带触发；下载后做 MD5 校验、防回滚检查和原子替换。
- 用户词典与常用语同步默认每 **2 小时**调度一次；语音个人词表 `ASRContext/context.db` 链接 `sqlcipher`（运行时读取钥匙串 `context_db_device_secret`），默认过期清理周期为 **30 天**。随包词典仅随客户端发版更新。

## 四层词表全景

| 层级 | 内容与规模 | 存储与加载位置 | 在线接口 | 默认更新频率 |
| :--- | :--- | :--- | :--- | :--- |
| 随包离线词典 | 键盘系统词典、领域词、二元模型、五笔/笔画、简繁 OpenCC、敏感词、ASR 辅助词典与候选排序微模型（33 文件，161.44 MB） | `DoubaoIme.app/.../OimeEngineResources.bundle/` 原地 `mmap` 只读映射 | 无（敏感词有独立云端覆盖通道） | 仅随客户端发版 |
| 离线语音辅助包 | `ner_model`（6 个序列标注模型）、`cppjieba_dict`、`pinyin_dict`（15 个有效文件，175.98 MB） | `~/Library/Application Support/DoubaoIme/ContextAuxModel/versions/1_1/context_aux_model/` | 见[离线模型直链与防火墙配置](../OFFLINE_MODEL_DOWNLOAD.md) | 随 `effect.snssdk.com` 元数据变更 |
| 公共云端词典 | 当前仅注册 `sensitive_word.dat`（`dict_type=1`） | `~/Library/Application Support/DoubaoIme/EngineUserIndependent/`（覆盖随包同名敏感词） | `https://ime.doubao.com/api/v2/cloud_dict/pull` | 默认 2 小时（可配 `cloud_dict_check_interval`） |
| 个人词库与同步 | 用户词典、常用语、剪贴板、联系人、纠错记录与热词缓存 | `EngineUserDict/`、`EngineSync/`、`ASRContext/context.db` | `/api/v2/sync/*`、`/api/v2/stream/sync/upload`、`/api/v3/context/ime/*` | 引擎同步默认 2 小时；语音 DB 清理默认 30 天 |

## 字符串混淆与还原算法（`OimeEngine`）

`OimeEngine` ARM64 切片内置三组按位循环移位加固定常量异或的混淆/还原函数（无外部加密库调用，内嵌 zlib 1.3.2 仅用于同步与压缩流）：

| 位宽 | 函数与 ARM64 偏移 | 常量密钥 | 加密公式 | 解密公式 | 随包词典与调用方 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 8 位 | `EncryptChar`（`0x1fde00`） / `DecryptChar`（`0x1fde18`） | `0xA5` | `ror8(c ^ 0xA5, 3)` | `rol8(c, 3) ^ 0xA5` | 无随包词典使用；用于 `UsrDict`、`UsrBigramDict::ValueSliceToInputWord`、`Engine::ParseAssociationResponse`、`ParseCloudAssoResponseJson`、`MakeFeedbackContent` |
| 16 位 | `EncryptChar16`（`0x1fdf98`） / `DecryptChar16`（`0x1fdfb0`） | `0x65C9` | `ror16(u ^ 0x65C9, 7)` | `rol16(u, 7) ^ 0x65C9` | **随包 3 份**：`sys_big_dict.dat`、`field.dat`、`extension.dat`（`1,459,713` 条词条）；另用于 `CloudHotWordDict`、`CloudPrefetchDict`、`UsrDict`、`UsrBigramDict`、`UsrHistoryBigramDict`、`UsrEnhanceDict`、`AsrUserNerDict`、`ContactDict`、`LegacyCommonPhraseDict`、`UsrWubiDict`、`wubi::UsrBigramDict`、`bihua::UsrBigramDict` |
| 32 位 | `EncryptChar32`（`0x1fdfc8`） / `DecryptChar32`（`0x1fdfdc`） | `0x4B273E1C` | `ror32(u ^ 0x4B273E1C, 4)` | `rol32(u, 4) ^ 0x4B273E1C` | 仅存在辅助函数，未在随包词典中观察到调用 |

上述算法已由 [verify_lexicon.py](verify_lexicon.py) 的 `--self-test` 全量验证（8 位 256 值与 16 位 65,536 值穷举往返通过，并覆盖 `sys_big_dict.dat` / `field.dat` / `extension.dat` 实测向量）：

- `bytes.fromhex("e7ed7c80")` → `"阿安"`（`sys_big_dict.dat`）
- `bytes.fromhex("cb10cb18")` → `"AE"`（`field.dat`）
- `bytes.fromhex("cb1007ac")` → `"A星"`（`extension.dat`）

## 安装包随附词典（`OimeEngineResources.bundle`）

`DoubaoIme.app/Contents/Frameworks/OimeEngine.framework/Versions/A/Resources/OimeEngineResources.bundle/` 合计 **161,437,860 B**（161.44 MB，按十进制 `1 MB = 10^6 B` 计）：21 份为 `GeneralTrie` 或定制二进制词典（158.62 MB，其中 `asr/` 占 7.26 MB，构建日期跨度 `2022-09-09` 至 `2026-10-16`），4 份为明文 `OPENCC_MARISA_0.2.5` 简繁字典（1.04 MB），8 份为 `.micro` / `.bin` 排序与策略微模型（1.77 MB）。

`OimeEngine` 启动时通过内建的 30 项「逻辑名 ↔ 12 位十六进制文件名」映射表还原文件名，并由 `PyDictManager::LoadSysDict` 加载。

### `GeneralTrie` 48 字节文件头与记录布局

15 份词典使用标准 48 字节小端 `uint32` 头部与单调扁平 Trie（其余 6 份 `syllable.dat`、`sys_bigram.dat`、`correct.dat`、`sys_bihua.dat`、`emotion_pic_dict.dat` 与 `wubi86_sys.dat` 采用各自长度的定制头；`wubi86_sys.dat` 由 `1,436,680` + `2,257,112` + `129,432` B 三段拼接，`sys_bihua.dat` 高熵 `7.48` 来自 3 字节紧凑节点与笔画位字段打包）：

| 偏移（字节） | 字段 | 说明 |
| :--- | :--- | :--- |
| `0..3` | `type_id` | 词典类型编号（例如 `11002` = `sys.dat`，`12012` = `sensitive_word.dat`，`21001` = `english_sys.dat`） |
| `4..7` | `build_date` | 十进制构建日期 `YYYYMMDD`（15 份 `GeneralTrie` 跨度 `2023-01-05` 至 `2026-10-16`） |
| `8..11` | `header_bytes` | 头部字节数（标准值为 `48`） |
| `12..15` | `file_bytes` | 文件总字节数（15 份 `GeneralTrie` 均与磁盘实测一致） |
| `16..19` | `trie_nodes` | Trie 节点数 |
| `20..27` | `trie_offset` / `trie_bytes` | Trie 区起始偏移与字节数；节点宽度为 `9` B（`<BII`）、`10` B（`<HII`）或 `16` B（`<IIII`，Aho-Corasick 含 failure 链接） |
| `28..31` | `data_count` | 非空值节点数（单个值节点可拼接多条记录） |
| `32..39` | `value_offset` / `value_bytes` | 值数据区偏移与字节数（节点 `i` 的切片为 `val[w2[i] : w2[i+1]]`） |
| `40..47` | `extend_offset` / `extend_bytes` | 扩展数据区偏移与字节数 |

已确认的关键值区格式（均由 [extract_lexicon.py](extract_lexicon.py) 零误差全量解包）：

- `sys_big_dict.dat`（`12035`）与 `extension.dat`（`11006`）：`freq(u16) + syl_bytes(u16) + syl_ids(u16[]) + word_bytes(u16) + DecryptChar16(UTF-16LE)`。
- `field.dat`（`12031`）：`freq(u16) + flag(u16) + syl_bytes(u16) + syl_ids(u16[]) + word_bytes(u16) + DecryptChar16(UTF-16LE)`。
- `sys.dat`（`11002`）：`freq(u16) + meta_u32(u32) + id_bytes(u16) + c2id_idx(u16[])`，索引扩展区 `ext[1158394]` 的 32,351 项 `(char_cp | syl_id << 16)` 明文映射表。
- `sensitive_word.dat`（`12012`）与 `asr_modify_exempt_word.dat`（`12048`）：16 B Aho-Corasick 节点 `(codepoint_u32, failure_idx_u32, first_child_u32, value_offset_u32)`，明文存放词条。

### 随包文件明细（按体积降序）

下表覆盖全部 33 个随包文件（8 个 `.micro` / `.bin` 微模型按用途合并为 3 行展示合计字节数；`词条 / 节点` 列对 4 份多记录值流词典标注 `解出词条数（非空节点数）`，单文件哈希与 `decoded_record_count` 见[词表与辅助资源清单](bundled-lexicon-inventory.json)）。

| 随包路径 | 逻辑名 | 大小 (B) | 格式 / 编号 | 编码 / 混淆 | 构建日期 | 词条 / 节点 | 用途 |
| :--- | :--- | ---: | :--- | :--- | :--- | ---: | :--- |
| `c48352298dbd` | `field.dat` | 46,589,478 | `GeneralTrie` `12031` | **`DecryptChar16`** | `2025-05-20` | 899,317（884,428） | 专业/领域词典（全包最大） |
| `9f9ec5e462c2` | `sys_bigram.dat` | 26,090,856 | 定制头 108 B · `11003` | 定制二进制 | `2026-03-13` | — | 拼音系统二元语言模型 |
| `991bca749d55` | `sys.dat` | 22,489,110 | `GeneralTrie` `11002` | 明文 ID 查表（`c2id`） | `2026-03-13` | 791,536（620,881） | 拼音主系统词典 |
| `7cbf0cdb728e` | `sys_big_dict.dat` | 19,421,086 | `GeneralTrie` `12035` | **`DecryptChar16`** | `2026-09-30` | 537,480（537,310） | 拼音系统大词典 |
| `6ee457976f14` | `english_sys.dat` | 11,860,103 | `GeneralTrie` `21001` | 明文 ASCII | `2025-08-16` | 144,357 | 英文系统词典 |
| `ca0f31c7f384` | `sensitive_word.dat` | 9,596,972 | `GeneralTrie` `12012` | 明文 UTF-32 AC Trie | `2026-10-16` | 44,223 | 敏感词兜底库（可被云端覆盖） |
| `asr/90afacc4f089` | `asr_ngram_dict.dat` | 7,235,000 | `GeneralTrie` `12032` | 明文 UTF-8 键 | `2025-05-23` | 310,388 | ASR N-gram 词级语言模型 |
| `09aee556b1a0` | `sys_bihua.dat` | 6,955,264 | 定制头 224 B · `11009` | 定制二进制 | `2026-09-17` | — | 笔画系统词典 |
| `642794bb90df` | `wubi86_sys.dat` | 3,823,224 | 定制头 28 B · `31001` | 定制二进制（三段） | `2023-04-07` | — | 五笔 86 系统词典 |
| `56b00eaaf9b6` | `correct.dat` | 1,601,756 | 定制头 80 B · `11004` | 定制二进制 | `2022-09-09` | — | 拼写纠错词典 |
| `d9fb456e30c0` | `extension.dat` | 1,107,036 | `GeneralTrie` `11006` | **`DecryptChar16`** | `2023-01-05` | 22,916（22,150） | 扩展词典 |
| `636f49ed508e` | `sim_trad_phrases.dat` | 924,924 | OpenCC MARISA 0.2.5 | 明文 MARISA | — | — | 简转繁短语映射 |
| `8ce02a28dedf` | `sys_poem_gram.dat` | 860,471 | `GeneralTrie` `11010` | 明文 UTF-16LE | `2024-05-07` | 5,966 | 诗词 N-gram |
| `Inferdeepfm*.micro*.bin` | （未进混淆表） | 1,592,048 | DeepFM 微模型（4 个合并） | 模型权重 | — | — | arm64 / x64 候选排序（含 `_end`） |
| `84ac6a563f50` | `follow_dict.dat` | 349,774 | `GeneralTrie` `12037` | 明文 UTF-16LE | `2025-12-10` | 5,510 | 跟词/联想词典 |
| `66c18d5eaa2e` | `incorrect_syllable.dat` | 257,016 | `GeneralTrie` `12034` | 明文 UTF-16LE | `2025-07-16` | 6,308（6,245） | 错音节/模糊音纠错 |
| `0327c67597fd` | `syllable.dat` | 245,062 | 定制头 64 B · `11001` | 定制二进制 | `2026-03-18` | — | 拼音音节表 |
| `5a272508274f` | `emotion_pic_dict.dat` | 92,308 | 定制头 36 B · `12041` | 定制二进制 | `2025-03-23` | — | 表情/Emoji 触发词典 |
| `945d832b70b0` | `trad_sim_characters.dat` | 64,094 | OpenCC MARISA 0.2.5 | 明文 MARISA | — | — | 繁转简单字映射 |
| `d9cce8a55257.micro{,.x64}` | `mlp_local` | 92,864 | MLP 微模型（2 个合并） | 模型权重 | — | — | 本地候选决策 |
| `a35866d14c43` | `sim_trad_characters.dat` | 45,384 | OpenCC MARISA 0.2.5 | 明文 MARISA | — | — | 简转繁单字映射 |
| `3aa2ea70d0b2.micro{,.x64}` | `mlp_for_cloud` | 85,360 | MLP 微模型（2 个合并） | 模型权重 | — | — | 云端请求触发决策 |
| `asr/2c57d1948fe3` | `asr_modify_exempt_word.dat` | 14,134 | `GeneralTrie` `12048` | 明文 UTF-32 AC Trie | `2026-08-12` | 251 | ASR 纠错豁免词典 |
| `ac5ee95964d3` | `quantifier.dat` | 12,658 | `GeneralTrie` `12017` | 明文 UTF-16LE | `2023-08-29` | 335 | 量词词典 |
| `203edb1b31cc` | `sys_url.dat` | 11,252 | `GeneralTrie` `41001` | 明文 ASCII | `2023-08-28` | 109 | URL 域名补全 |
| `d28f090e48f3` | `trad_sim_phrases.dat` | 9,782 | OpenCC MARISA 0.2.5 | 明文 MARISA | — | — | 繁转简单语映射 |
| `asr/281be8420195` | `asr_char_error_dict.dat` | 9,292 | `GeneralTrie` `12029` | 明文 UTF-16LE | `2025-03-15` | 661（376） | ASR 易错字替换 |
| `8bf1ace21a9c` | `sys_emailaddress.dat` | 1,552 | `GeneralTrie` `41002` | 明文 ASCII | `2023-08-28` | 15 | 邮箱后缀补全 |

映射表中另外预留了 3 个条目，macOS 安装包内未随附：`sys_custom_phrase.dat`（`789fc26272bd`）、`handwriting_dict.dat`（`b2de1ebe3b18`）、`crnn_model_vocab.txt`（`dca5c4868208`）。后两者属于移动端手写识别资源。

## 独立下载的离线语音辅助包（`acllm_context_model_mac`）

官方 CDN 下载地址与 LuLu 防火墙放行规则见[离线模型直链与防火墙配置](../OFFLINE_MODEL_DOWNLOAD.md)。该 ZIP 包大小 **108,300,553 B**（108.30 MB，MD5 `32c387bc13445d1b020077c168c0d2c9`），解压目录为 `~/Library/Application Support/DoubaoIme/ContextAuxModel/versions/1_1/context_aux_model/`。压缩包共 25 个条目（含 macOS `.DS_Store` 与 `__MACOSX/` 资源叉，总解压 175,993,348 B）；剔除元数据后为 **15 个有效文件 / 175,981,852 B**（175.98 MB）：

| 子目录 | 文件数 | 大小 (B / MB) | 关键内容与说明 |
| :--- | ---: | ---: | :--- |
| `ner_model/` | 10 | 169,792,820（169.79 MB） | 6 个 `#mdl#2#` 序列标注模型（经阈值 `0.2` 剪枝，总压缩率 `29.38%`）：通用 `ner_8kw_0827_pc1_25.convert`（110.42 MB，705.3 万 → 450.5 万特征）、视频 `video_ner_v3_0122_10.convert`（49.53 MB）、美食 `food_ner_model_15.convert`（4.04 MB）、医疗 `med_ner_model_new_10.convert`（2.97 MB）、汽车 `car_ner_model_15.convert`（1.90 MB）、数码 `digi_ner_model_10.convert`（0.92 MB）；其余 4 个文件为 `meta.json`、`compression_result.json`、`user.txt`（6 行）与 `current_revision`（2021-04-30） |
| `cppjieba_dict/` | 3 | 5,590,977（5.59 MB） | `jieba.dict.utf8`（5,071,189 B，348,981 行）、`hmm_model.utf8`（519,739 B，34 行）与 4 行默认 `user.dict.utf8`；运行时通过 `CPPJIEBA_TRIE_CACHE_DIR` 生成 `cppjieba_trie_v%u_%016llx_%016llx_%d.cache` 缓存 |
| `pinyin_dict/` | 2 | 598,055（0.60 MB） | `hzpy-utf8.txt`（568,379 B，26,851 行，汉字→拼音/声韵母/Unicode）与 `simplified2traditional.txt`（29,676 B，2,473 行） |

## 在线获取、实时查询与同步接口

扫描整个 `DoubaoIme.app`（`DoubaoIme`、`DoubaoImeSettings`、`OimeEngine`、`OimeCommon`、`libime_net_sdk.dylib` 等）确认，词表相关联网分为三类：公共词典下发、实时云端候选/上下文辅助、个人词库与常用语同步。

| 接口 | 调用方 | 用途 | 关键参数 / 字段 / 控制项 |
| :--- | :--- | :--- | :--- |
| `https://ime.doubao.com/api/v2/cloud_dict/pull` | `OimeEngine`（`CloudDictManager`） | 公共云端词典增量检查（当前仅注册 `dict_type=1` 敏感词 `sensitive_word.dat`） | 发送 `dict_type`、`start_version_seq` 与 `Accept-Encoding: identity`；响应校验 `has_update`、`last_version_seq`、`download_url`（仅限 `https://`）、`content_md5` |
| `https://ime.doubao.com/obric/ime/cloud/convert` | `OimeEngine` | 实时云端拼音转换与候选补全 | 与本地候选融合（`ParseCloudAndLLMResponse`） |
| `https://ime.doubao.com/api/v1/ailab/transform` | `OimeEngine` | 实时云端文本变换 | — |
| `https://effect.snssdk.com/model/api/arithmetics` + `*.byteeffecttos.com` | `DoubaoIme`（`OimeOfflineModel`） | 查询并下载离线语音辅助包 `acllm_context_model_mac` | 详见[离线模型直链与防火墙配置](../OFFLINE_MODEL_DOWNLOAD.md) |
| `https://ime.doubao.com/api/v2/sync/{version,push,pull}` + `/api/v2/stream/sync/upload` | `OimeEngine`（`SyncTaskManager` / `CommonPhraseSyncTaskManager`） | 两者均经 `SyncNetworkClient` 同步用户词典（`server_user_side_full.dat` / `usr_side_dict.dat`）与常用语（`common_phrase_dict.dat`） | 校验 `last_version_seq`、`object_key` 与 `url`；下载临时包为 `common_phrase_sync_download.gz` |
| `/api/v2/sync/{last_version,pull,push,settings}` | `DoubaoIme`（`WaveAccountSync`） | 宿主账号同步（同步设置、模糊音、最近标点及词库开关；相对路径，域名由宿主网络层拼接） | 触发事件含 `entryActive`、`accountChanged`、`remoteSignal`、`keyboardProcessLaunch`、`keyboardExpand`、`hostAppActive` |
| `/api/v3/context/ime/{user_words,modify_pair/v2,ner}` | `DoubaoIme`（`OimeAudio`） | 上报个人热词、语音后手动修改对（`modify_pair`）并辅助上下文识别（相对路径，域名由宿主网络层拼接） | 受 `privacy.smart_input.cloud_use_user_words`、`disable_user_words` 控制 |
| `https://is.snssdk.com/service/settings/v3/` | `DoubaoIme` → `EngineCloudConfigurationBridge` | 拉取服务端配置 JSON 并交给 `OimeEngine.ABTest.SetSettingsConfig` | 客户端支持解析 `cloud_dict_check_interval`（秒） |

### 敏感词云端覆盖链路

1. 宿主通过 `OimeCommon.PathManager.createEngineUserIndependentDirectory()` 创建 `~/Library/Application Support/DoubaoIme/EngineUserIndependent/`，调用 `setUserIndependentPath:` 传入 `OimeEngine`（同时传给 `CloudDictManager` 与 `SensitiveWordDictStore`）。
2. `SensitiveWordDictStore` 注册 `CloudDictType=1`（`sensitive_word.dat`）。
3. 任意输入模式（拼音、英文、五笔、笔画）完成一次输入后调用 `NotifyCloudDictInputFinished()`；距上次检查超过间隔时发起拉取。
4. 下载校验通过后，经 `pending.json` → 原子 `rename` → `installed.json` 提交，状态记录在 `.cloud_dict_1_*` 与 `schedule.json`；加载失败或版本回退时保留旧快照（`rollback rejected`）或回退到随包 `ca0f31c7f384`。

`OimeEngine` 另外在 `LoadUserDict` 中支持 `cloud_hot_word.dat`（通过 `Engine::UpdateCloudTask` 刷新）与 `cloud_prefetch_word.dat`（缺失或失败直接忽略），这两者不走 `CloudDictManager`。

## 本地加载目录与更新频率

### `~/Library/Application Support/DoubaoIme/` 词表相关目录

| 相对路径 | 对应组件 | 主要文件 / 表 |
| :--- | :--- | :--- |
| `EngineUserIndependent/` | `CloudDictManager`、`SensitiveWordDictStore` | 云端 `sensitive_word.dat`、`.cloud_dict_1_*`、`pending.json`、`installed.json`、`schedule.json` |
| `EngineUserDict/`（含 `EngineUserDictAccounts`） | `OimeEngine`、`WaveAccountSync` | 按账号隔离的用户词典：`usr.dat`、`usr_bigram.dat`、`usr_history_bigram.dat`、`usr_enhance.dat`、`usr_side_dict.dat`、`usr_url.dat`、`usr_emailaddress.dat`、`common_phrase_dict.dat`、`clipboard_dict.dat`、`contact.dat`、`asr_user_ner_dict.dat`、`asr_user_correct_dict.dat`、`english_usr*.dat`、`wubi*_usr*.dat`、`usr_bihua*.dat`（以及 `cloud_hot_word.dat`、`cloud_prefetch_word.dat`） |
| `EngineSync/` | `SyncTaskManager`、`CommonPhraseSyncTaskManager` | 同步状态与临时文件（`server_user_side_full.dat`、`common_phrase_sync_download.gz` 等） |
| `ContextAuxModel/versions/1_1/context_aux_model/` | `SAMICORE`（语音上下文） | `ner_model/`、`cppjieba_dict/`、`pinyin_dict/` |
| `ASRContext/context.db` | `SAMICORE`（链接 `sqlcipher`，运行时读取钥匙串 `context_db_device_secret`） | `modify_pair` 与 `user_word` 两张个人语音上下文表 |

### 更新频率、超时与重试参数

下表只列出二进制中直接反汇编确认的常量；未见硬编码周期的条目不作推测。

| 机制 | 默认周期 / 保留期 | 触发方式 | 超时与重试（静态实测） |
| :--- | :--- | :--- | :--- |
| `CloudDictManager`（敏感词） | `7,200,000 ms`（2 小时）；可被 `cloud_dict_check_interval`（秒）覆盖 | 拼音/英文/五笔/笔画 `OnFinishInput()` 后检查 | `pull` 与 `download` 各最多 **4 次尝试**（`attempt={}/4`）；请求结构体超时初值 `3,000 ms`（未确认宿主网络层是否覆盖） |
| `SyncTaskManager`（用户词典） | `7,200,000 ms`（2 小时） | 账号加载、状态变化与调度触发 | 控制请求 `5,000 ms`；上传/下载 `180,000 ms`；手动同步 `30,000 ms` |
| `CommonPhraseSyncTaskManager`（常用语） | `7,200,000 ms`（2 小时） | `AccountOrDictLoaded`、`CloudVersionUpdated`、`ScheduleSync` | 版本/推送/拉取超时 `5,000 ms`（支持失败重试计数） |
| `ASRContext/context.db` 清理 | 默认 **30 天**（`CleanModifyPair` / `CleanUserWord`） | 清理任务调用 | — |
| `tryUploadUserWords()` | 未见静态硬编码固定秒数（依赖运行期状态） | 输入法失活 / 会话结算流程 | — |
| 随包 `OimeEngineResources.bundle` | 仅随客户端发版更新 | 安装 / 升级 `.app` | — |
| `acllm_context_model_mac` | 仅随服务端元数据变更 | 客户端离线模型下载/更新流程 | 见上文 `effect.snssdk.com` 链接 |

## 分析来源与边界

- 分析样本：`DoubaoImeInstaller_v1020102_release_20261223_173313_9baf16f6.zip`（207,109,696 B）、`OimeEngine`（SHA-256 `6ab029cc2062d545722c77ec01bb5457c0744e75725991e18781ba4ec91158ca`）、`OimeCommon`（SHA-256 `a2fb8607f7fe0b8f43061fc1b65d6cca4285dbc82e20a06e41aece5d5648d893`）以及官方 CDN `acllm_context_model_mac` `1.1`（MD5 `32c387bc13445d1b020077c168c0d2c9`）。
- 本分析为只读静态分析（未在 macOS 实机抓包）。服务端实时返回的 `cloud_dict_check_interval` 取值、`/api/v2/cloud_dict/pull` 实际载荷内容、`WaveAccountSync` 与 `tryUploadUserWords()` 在运行期的具体节流间隔、`ASRContext/context.db` 的 SQLCipher 实机建库参数不在本文档断言范围内。
