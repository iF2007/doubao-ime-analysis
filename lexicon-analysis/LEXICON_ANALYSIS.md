# 1.2.1 词表组成、混淆解密与在线更新分析

本文档说明豆包输入法 macOS `1.2.1`（Build Number `1020102`）里全部词表、词典和语言模型：包内自带什么、怎么混淆和解密、放在哪里和如何加载、有哪些联网拉取或同步接口、多久更新一次。逐文件 SHA-256、MD5、编码方式、混淆参数与文件头字段见[文件清单 JSON](bundled-lexicon-inventory.json)；各词表格式样本见[样本目录](samples/README.md)；运行命令见[复现校验、解密与提取](../README.md#复现校验解密与提取)。

## 核心结论

- 词表分成 4 层：安装包自带的键盘与轻量 ASR 词典（`OimeEngineResources.bundle`，33 个文件）、单独下载的离线语音上下文辅助包（`acllm_context_model_mac`）、公共云端词典（目前只注册敏感词 `sensitive_word.dat`），以及本地个人词库与同步文件。
- 随包词典没有 FLUTE/ChaCha20/AES 这类容器加密，但有两层简单混淆：30 项「真实文件名 ↔ 12 位十六进制文件名」路径映射，以及正文按位循环移位异或（`sys_big_dict.dat`、`field.dat`、`extension.dat` 占全包 41.6%，和多类用户/云端词典共用 `DecryptChar16` / `DecryptChar`）。`sys.dat` 是明文 `c2id` ID 查表，其余 11 份 `GeneralTrie` 的键和值都是明文。
- 纯标准库工具 [verify_lexicon.py](verify_lexicon.py) 和 [extract_lexicon.py](extract_lexicon.py) 可以检查全包哈希、`GeneralTrie` 偏移大小与记录格式、还原文件名，并导出全部 15 份 `GeneralTrie` 词典（共 **2,769,372** 条记录）。
- 随包词典不解压也不复制，直接由 `OimeEngine.engineSystemDictPath` 定位并在原处只读映射到内存（`mmap` / `madvise`）；公共敏感词从 `/api/v2/cloud_dict/pull` 拉取（校验 MD5、拒绝旧版本覆盖、写入临时文件后再替换），与用户词典、常用语同步都默认每 **2 小时**检查一次。
- 个人语音上下文数据库 `ASRContext/context.db` 链接了 `sqlcipher`（运行时从钥匙串读取 `context_db_device_secret`），默认 **30 天**清理一次过期记录；随包词典只在客户端更新时跟着换。

## 四层词表汇总

| 层级 | 内容与大小 | 存放与加载位置 | 联网接口 | 默认更新频率 |
| :--- | :--- | :--- | :--- | :--- |
| 随包离线词典 | 键盘系统词典、领域词、二元模型、五笔/笔画、简繁 OpenCC、敏感词、ASR 辅助词典与候选排序微模型（33 文件，161.44 MB） | `DoubaoIme.app/.../OimeEngineResources.bundle/` 原地 `mmap` 只读映射 | 无（敏感词有独立云端覆盖接口） | 随客户端版本更新 |
| 离线语音辅助包 | `ner_model`（6 个序列标注模型）、`cppjieba_dict`、`pinyin_dict`（15 个有效文件，175.98 MB） | `~/Library/Application Support/DoubaoIme/ContextAuxModel/versions/1_1/context_aux_model/` | 见[CDN 直链与防火墙规则](../OFFLINE_MODEL_DOWNLOAD.md) | 随 `effect.snssdk.com` 返回的新版本更新 |
| 公共云端词典 | 目前只注册 `sensitive_word.dat`（`dict_type=1`） | `~/Library/Application Support/DoubaoIme/EngineUserIndependent/`（覆盖随包同名敏感词） | `https://ime.doubao.com/api/v2/cloud_dict/pull` | 默认 2 小时（可被 `cloud_dict_check_interval` 覆盖） |
| 个人词库与同步 | 用户词典、常用语、剪贴板、联系人、纠错记录与热词缓存 | `EngineUserDict/`、`EngineSync/`、`ASRContext/context.db` | `/api/v2/sync/*`、`/api/v2/stream/sync/upload`、`/api/v3/context/ime/*` | 引擎同步默认 2 小时；语音 DB 清理默认 30 天 |

## 字符串混淆与还原算法（`OimeEngine`）

`OimeEngine` ARM64 切片内置三组「按位循环移位 + 固定常量异或」的混淆和还原函数（不调用外部加密库；内置 zlib 1.3.2 只用于同步压缩）：

| 位宽 | 函数与 ARM64 偏移 | 常量 | 加密公式 | 解密公式 | 使用位置 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 8 位 | `EncryptChar`（`0x1fde00`） / `DecryptChar`（`0x1fde18`） | `0xA5` | `ror8(c ^ 0xA5, 3)` | `rol8(c, 3) ^ 0xA5` | 无随包词典使用；用于 `UsrDict`、`UsrBigramDict::ValueSliceToInputWord`、`Engine::ParseAssociationResponse`、`ParseCloudAssoResponseJson`、`MakeFeedbackContent` |
| 16 位 | `EncryptChar16`（`0x1fdf98`） / `DecryptChar16`（`0x1fdfb0`） | `0x65C9` | `ror16(u ^ 0x65C9, 7)` | `rol16(u, 7) ^ 0x65C9` | 随包 3 份：`sys_big_dict.dat`、`field.dat`、`extension.dat`（1,459,713 条词条）；另用于 `CloudHotWordDict`、`CloudPrefetchDict`、`UsrDict`、`UsrBigramDict`、`UsrHistoryBigramDict`、`UsrEnhanceDict`、`AsrUserNerDict`、`ContactDict`、`LegacyCommonPhraseDict`、`UsrWubiDict`、`wubi::UsrBigramDict`、`bihua::UsrBigramDict` |
| 32 位 | `EncryptChar32`（`0x1fdfc8`） / `DecryptChar32`（`0x1fdfdc`） | `0x4B273E1C` | `ror32(u ^ 0x4B273E1C, 4)` | `rol32(u, 4) ^ 0x4B273E1C` | 只有辅助函数，随包词典未调用 |

[verify_lexicon.py](verify_lexicon.py) 的 `--self-test` 已对 8 位（全部 256 个值）和 16 位（全部 65,536 个值）做完整往返测试，并用随包文件里的真实字节验证：

- `bytes.fromhex("e7ed7c80")` 解码为 `"阿安"`（`sys_big_dict.dat`）
- `bytes.fromhex("cb10cb18")` 解码为 `"AE"`（`field.dat`）
- `bytes.fromhex("cb1007ac")` 解码为 `"A星"`（`extension.dat`）

## 安装包随附词典（`OimeEngineResources.bundle`）

`DoubaoIme.app/Contents/Frameworks/OimeEngine.framework/Versions/A/Resources/OimeEngineResources.bundle/` 总计 **161,437,860 B**（161.44 MB，按十进制 `1 MB = 10^6 B` 计算）：21 份 `GeneralTrie` 或定制二进制词典（158.62 MB，其中 `asr/` 占 7.26 MB，构建日期 `2022-09-09` 至 `2026-10-16`）、4 份明文 `OPENCC_MARISA_0.2.5` 简繁字典（1.04 MB）、8 份 `.micro` / `.bin` 排序与策略微模型（1.77 MB）。

`OimeEngine` 启动时通过内置的 30 项「真实文件名 ↔ 12 位十六进制文件名」映射表找到对应文件，再由 `PyDictManager::LoadSysDict` 加载。

### `GeneralTrie` 48 字节文件头与记录格式

15 份词典使用统一的 48 字节小端 `uint32` 文件头和有序扁平 Trie（其余 6 份 `syllable.dat`、`sys_bigram.dat`、`correct.dat`、`sys_bihua.dat`、`emotion_pic_dict.dat`、`wubi86_sys.dat` 用各自长度的文件头；`wubi86_sys.dat` 由 `1,436,680` + `2,257,112` + `129,432` B 三段拼接，`sys_bihua.dat` 熵值高（`7.48`）是因为用了 3 字节紧凑节点和笔画位打包，不是加密）：

| 偏移（字节） | 字段 | 说明 |
| :--- | :--- | :--- |
| `0..3` | `type_id` | 词典类型编号（例如 `11002` = `sys.dat`，`12012` = `sensitive_word.dat`，`21001` = `english_sys.dat`） |
| `4..7` | `build_date` | 十进制构建日期 `YYYYMMDD`（15 份 `GeneralTrie` 为 `2023-01-05` 至 `2026-10-16`） |
| `8..11` | `header_bytes` | 文件头长度（标准值 `48`） |
| `12..15` | `file_bytes` | 文件总字节数（15 份均与实际文件大小一致） |
| `16..19` | `trie_nodes` | Trie 节点数 |
| `20..27` | `trie_offset` / `trie_bytes` | Trie 区起始偏移与字节数；节点宽 `9` B（`<BII`）、`10` B（`<HII`）或 `16` B（`<IIII`，Aho-Corasick 含 failure 指针） |
| `28..31` | `data_count` | 有值的节点数（单个节点下可以连着存多条记录） |
| `32..39` | `value_offset` / `value_bytes` | 值数据区偏移与字节数（节点 `i` 对应 `val[w2[i] : w2[i+1]]`） |
| `40..47` | `extend_offset` / `extend_bytes` | 扩展数据区偏移与字节数 |

已确认的几类值区结构（全部可由 [extract_lexicon.py](extract_lexicon.py) 零误差解出）：

- `sys_big_dict.dat`（`12035`）与 `extension.dat`（`11006`）：`freq(u16) + syl_bytes(u16) + syl_ids(u16[]) + word_bytes(u16) + DecryptChar16(UTF-16LE)`。
- `field.dat`（`12031`）：`freq(u16) + flag(u16) + syl_bytes(u16) + syl_ids(u16[]) + word_bytes(u16) + DecryptChar16(UTF-16LE)`。
- `sys.dat`（`11002`）：`freq(u16) + meta_u32(u32) + id_bytes(u16) + c2id_idx(u16[])`，查扩展区 `ext[1158394]` 里 32,351 项 `(char_cp | syl_id << 16)` 明文表。
- `sensitive_word.dat`（`12012`）与 `asr_modify_exempt_word.dat`（`12048`）：16 B Aho-Corasick 节点 `(codepoint_u32, failure_idx_u32, first_child_u32, value_offset_u32)`，词条本身明文存放在节点上。

### 随包文件明细（按体积降序）

下表列出全部 33 个文件（8 个 `.micro` / `.bin` 微模型按用途合并为 3 行显示合计字节数；`词条 / 节点` 列对含多条记录的 4 份词典写作 `导出条数（有值节点数）`，单文件哈希与 `decoded_record_count` 见[文件清单 JSON](bundled-lexicon-inventory.json)）。

| 随包路径 | 真实文件名 | 大小 (B) | 格式 / 编号 | 编码 / 混淆 | 构建日期 | 词条 / 节点 | 用途 |
| :--- | :--- | ---: | :--- | :--- | :--- | ---: | :--- |
| `c48352298dbd` | `field.dat` | 46,589,478 | `GeneralTrie` `12031` | **`DecryptChar16`** | `2025-05-20` | 899,317（884,428） | 专业/领域词典（全包最大） |
| `9f9ec5e462c2` | `sys_bigram.dat` | 26,090,856 | 定制头 108 B · `11003` | 定制二进制 | `2026-03-13` | — | 拼音系统二元语言模型 |
| `991bca749d55` | `sys.dat` | 22,489,110 | `GeneralTrie` `11002` | 明文 ID 查表（`c2id`） | `2026-03-13` | 791,536（620,881） | 拼音主系统词典 |
| `7cbf0cdb728e` | `sys_big_dict.dat` | 19,421,086 | `GeneralTrie` `12035` | **`DecryptChar16`** | `2026-09-30` | 537,480（537,310） | 拼音系统大词典 |
| `6ee457976f14` | `english_sys.dat` | 11,860,103 | `GeneralTrie` `21001` | 明文 ASCII | `2025-08-16` | 144,357 | 英文系统词典 |
| `ca0f31c7f384` | `sensitive_word.dat` | 9,596,972 | `GeneralTrie` `12012` | 明文 UTF-32 AC Trie | `2026-10-16` | 44,223 | 本地默认敏感词库（可被云端覆盖） |
| `asr/90afacc4f089` | `asr_ngram_dict.dat` | 7,235,000 | `GeneralTrie` `12032` | 明文 UTF-8 键 | `2025-05-23` | 310,388 | ASR N-gram 词级语言模型 |
| `09aee556b1a0` | `sys_bihua.dat` | 6,955,264 | 定制头 224 B · `11009` | 定制二进制 | `2026-09-17` | — | 笔画系统词典 |
| `642794bb90df` | `wubi86_sys.dat` | 3,823,224 | 定制头 28 B · `31001` | 定制二进制（三段） | `2023-04-07` | — | 五笔 86 系统词典 |
| `56b00eaaf9b6` | `correct.dat` | 1,601,756 | 定制头 80 B · `11004` | 定制二进制 | `2022-09-09` | — | 拼写纠错词典 |
| `d9fb456e30c0` | `extension.dat` | 1,107,036 | `GeneralTrie` `11006` | **`DecryptChar16`** | `2023-01-05` | 22,916（22,150） | 扩展词典 |
| `636f49ed508e` | `sim_trad_phrases.dat` | 924,924 | OpenCC MARISA 0.2.5 | 明文 MARISA | — | — | 简转繁短语 |
| `8ce02a28dedf` | `sys_poem_gram.dat` | 860,471 | `GeneralTrie` `11010` | 明文 UTF-16LE | `2024-05-07` | 5,966 | 诗词 N-gram |
| `Inferdeepfm*.micro*.bin` | （未进映射表） | 1,592,048 | DeepFM 微模型（4 个合并） | 模型权重 | — | — | arm64 / x64 候选排序（含 `_end`） |
| `84ac6a563f50` | `follow_dict.dat` | 349,774 | `GeneralTrie` `12037` | 明文 UTF-16LE | `2025-12-10` | 5,510 | 跟词/联想词典 |
| `66c18d5eaa2e` | `incorrect_syllable.dat` | 257,016 | `GeneralTrie` `12034` | 明文 UTF-16LE | `2025-07-16` | 6,308（6,245） | 错音节/模糊音纠错 |
| `0327c67597fd` | `syllable.dat` | 245,062 | 定制头 64 B · `11001` | 定制二进制 | `2026-03-18` | — | 拼音音节表 |
| `5a272508274f` | `emotion_pic_dict.dat` | 92,308 | 定制头 36 B · `12041` | 定制二进制 | `2025-03-23` | — | 表情/Emoji 触发词典 |
| `945d832b70b0` | `trad_sim_characters.dat` | 64,094 | OpenCC MARISA 0.2.5 | 明文 MARISA | — | — | 繁转简单字 |
| `d9cce8a55257.micro{,.x64}` | `mlp_local` | 92,864 | MLP 微模型（2 个合并） | 模型权重 | — | — | 本地候选决策 |
| `a35866d14c43` | `sim_trad_characters.dat` | 45,384 | OpenCC MARISA 0.2.5 | 明文 MARISA | — | — | 简转繁单字 |
| `3aa2ea70d0b2.micro{,.x64}` | `mlp_for_cloud` | 85,360 | MLP 微模型（2 个合并） | 模型权重 | — | — | 是否发云端请求决策 |
| `asr/2c57d1948fe3` | `asr_modify_exempt_word.dat` | 14,134 | `GeneralTrie` `12048` | 明文 UTF-32 AC Trie | `2026-08-12` | 251 | ASR 纠错豁免词 |
| `ac5ee95964d3` | `quantifier.dat` | 12,658 | `GeneralTrie` `12017` | 明文 UTF-16LE | `2023-08-29` | 335 | 量词词典 |
| `203edb1b31cc` | `sys_url.dat` | 11,252 | `GeneralTrie` `41001` | 明文 ASCII | `2023-08-28` | 109 | 网址补全 |
| `d28f090e48f3` | `trad_sim_phrases.dat` | 9,782 | OpenCC MARISA 0.2.5 | 明文 MARISA | — | — | 繁转简单语 |
| `asr/281be8420195` | `asr_char_error_dict.dat` | 9,292 | `GeneralTrie` `12029` | 明文 UTF-16LE | `2025-03-15` | 661（376） | ASR 易错字替换 |
| `8bf1ace21a9c` | `sys_emailaddress.dat` | 1,552 | `GeneralTrie` `41002` | 明文 ASCII | `2023-08-28` | 15 | 邮箱后缀补全 |

映射表里另留了 3 个 macOS 包内没带的条目：`sys_custom_phrase.dat`（`789fc26272bd`）、`handwriting_dict.dat`（`b2de1ebe3b18`）、`crnn_model_vocab.txt`（`dca5c4868208`），后两者用于移动端手写识别。

## 独立下载的离线语音辅助包（`acllm_context_model_mac`）

官方 CDN 地址和 LuLu 规则见[CDN 直链与防火墙规则](../OFFLINE_MODEL_DOWNLOAD.md)。该 ZIP 包 **108,300,553 B**（108.30 MB，MD5 `32c387bc13445d1b020077c168c0d2c9`），解压到 `~/Library/Application Support/DoubaoIme/ContextAuxModel/versions/1_1/context_aux_model/`。ZIP 内共 25 项（含 macOS `.DS_Store` 和 `__MACOSX/`，总解压 175,993,348 B）；去掉这些无效文件后为 **15 个有效文件 / 175,981,852 B**（175.98 MB）：

| 子目录 | 文件数 | 大小 (B / MB) | 内容说明 |
| :--- | ---: | ---: | :--- |
| `ner_model/` | 10 | 169,792,820（169.79 MB） | 6 个 `#mdl#2#` 序列标注模型（按阈值 `0.2` 剪枝，总压缩率 `29.38%`）：通用 `ner_8kw_0827_pc1_25.convert`（110.42 MB，705.3 万 → 450.5 万特征）、视频 `video_ner_v3_0122_10.convert`（49.53 MB）、美食 `food_ner_model_15.convert`（4.04 MB）、医疗 `med_ner_model_new_10.convert`（2.97 MB）、汽车 `car_ner_model_15.convert`（1.90 MB）、数码 `digi_ner_model_10.convert`（0.92 MB）；其余 4 个文件为 `meta.json`、`compression_result.json`、`user.txt`（6 行）与 `current_revision`（2021-04-30） |
| `cppjieba_dict/` | 3 | 5,590,977（5.59 MB） | `jieba.dict.utf8`（5,071,189 B，348,981 行）、`hmm_model.utf8`（519,739 B，34 行）与 4 行默认 `user.dict.utf8`；运行时经 `CPPJIEBA_TRIE_CACHE_DIR` 生成 `cppjieba_trie_v%u_%016llx_%016llx_%d.cache` 缓存 |
| `pinyin_dict/` | 2 | 598,055（0.60 MB） | `hzpy-utf8.txt`（568,379 B，26,851 行，汉字→拼音/声韵母/Unicode）与 `simplified2traditional.txt`（29,676 B，2,473 行） |

## 在线获取、实时查询与同步接口

扫描整个 `DoubaoIme.app`（`DoubaoIme`、`DoubaoImeSettings`、`OimeEngine`、`OimeCommon`、`libime_net_sdk.dylib` 等）后，词表联网分成三类：公共词典下载、实时云端候选/上下文辅助、个人词库与常用语同步。

| 接口 | 调用方 | 用途 | 关键参数 / 字段 |
| :--- | :--- | :--- | :--- |
| `https://ime.doubao.com/api/v2/cloud_dict/pull` | `OimeEngine`（`CloudDictManager`） | 检查并下载公共云端词典（目前只注册 `dict_type=1` 敏感词 `sensitive_word.dat`） | 请求带 `dict_type`、`start_version_seq` 和 `Accept-Encoding: identity`；响应校验 `has_update`、`last_version_seq`、`download_url`（只接受 `https://`）、`content_md5` |
| `https://ime.doubao.com/obric/ime/cloud/convert` | `OimeEngine` | 实时云端拼音转文字与候选词 | 与本地候选合并（`ParseCloudAndLLMResponse`） |
| `https://ime.doubao.com/api/v1/ailab/transform` | `OimeEngine` | 实时云端文本改写 | — |
| `https://effect.snssdk.com/model/api/arithmetics` + `*.byteeffecttos.com` | `DoubaoIme`（`OimeOfflineModel`） | 查询并下载离线语音辅助包 `acllm_context_model_mac` | 见[CDN 直链与防火墙规则](../OFFLINE_MODEL_DOWNLOAD.md) |
| `https://ime.doubao.com/api/v2/sync/{version,push,pull}` + `/api/v2/stream/sync/upload` | `OimeEngine`（`SyncTaskManager` / `CommonPhraseSyncTaskManager`） | 经 `SyncNetworkClient` 同步用户词典（`server_user_side_full.dat` / `usr_side_dict.dat`）与常用语（`common_phrase_dict.dat`） | 校验 `last_version_seq`、`object_key` 与 `url`；下载临时包为 `common_phrase_sync_download.gz` |
| `/api/v2/sync/{last_version,pull,push,settings}` | `DoubaoIme`（`WaveAccountSync`） | 账号同步（设置、模糊音、最近标点及词库同步开关；相对路径，域名由主程序拼接） | 触发时机包括 `entryActive`、`accountChanged`、`remoteSignal`、`keyboardProcessLaunch`、`keyboardExpand`、`hostAppActive` |
| `/api/v3/context/ime/{user_words,modify_pair/v2,ner}` | `DoubaoIme`（`OimeAudio`） | 上报个人热词和语音后手动修改记录（`modify_pair`）辅助识别（相对路径，域名由主程序拼接） | 受 `privacy.smart_input.cloud_use_user_words`、`disable_user_words` 控制 |
| `https://is.snssdk.com/service/settings/v3/` | `DoubaoIme` → `EngineCloudConfigurationBridge` | 拉取服务端配置 JSON 并传给 `OimeEngine.ABTest.SetSettingsConfig` | 客户端支持解析 `cloud_dict_check_interval`（秒） |

### 敏感词云端覆盖流程

1. 主程序通过 `OimeCommon.PathManager.createEngineUserIndependentDirectory()` 创建 `~/Library/Application Support/DoubaoIme/EngineUserIndependent/`，调用 `setUserIndependentPath:` 传给 `OimeEngine`（同时交给 `CloudDictManager` 和 `SensitiveWordDictStore`）。
2. `SensitiveWordDictStore` 注册 `CloudDictType=1`（`sensitive_word.dat`）。
3. 任意输入模式（拼音、英文、五笔、笔画）完成一次输入后调用 `NotifyCloudDictInputFinished()`；距上次检查超过间隔就发起拉取。
4. 下载校验通过后，先写入 `pending.json`，再直接替换（`rename`）并更新 `installed.json`，状态保存在 `.cloud_dict_1_*` 与 `schedule.json`；加载失败或版本变低时保留旧文件（`rollback rejected`）或退回随包的 `ca0f31c7f384`。

`OimeEngine` 在 `LoadUserDict` 里还支持 `cloud_hot_word.dat`（经 `Engine::UpdateCloudTask` 刷新）与 `cloud_prefetch_word.dat`（缺失或失败直接忽略），这两者不走 `CloudDictManager`。

## 本地加载目录与更新频率

### `~/Library/Application Support/DoubaoIme/` 相关目录

| 相对路径 | 对应组件 | 主要文件 / 表 |
| :--- | :--- | :--- |
| `EngineUserIndependent/` | `CloudDictManager`、`SensitiveWordDictStore` | 云端 `sensitive_word.dat`、`.cloud_dict_1_*`、`pending.json`、`installed.json`、`schedule.json` |
| `EngineUserDict/`（含 `EngineUserDictAccounts`） | `OimeEngine`、`WaveAccountSync` | 按账号分开的用户词典：`usr.dat`、`usr_bigram.dat`、`usr_history_bigram.dat`、`usr_enhance.dat`、`usr_side_dict.dat`、`usr_url.dat`、`usr_emailaddress.dat`、`common_phrase_dict.dat`、`clipboard_dict.dat`、`contact.dat`、`asr_user_ner_dict.dat`、`asr_user_correct_dict.dat`、`english_usr*.dat`、`wubi*_usr*.dat`、`usr_bihua*.dat`（以及 `cloud_hot_word.dat`、`cloud_prefetch_word.dat`） |
| `EngineSync/` | `SyncTaskManager`、`CommonPhraseSyncTaskManager` | 同步状态与临时文件（`server_user_side_full.dat`、`common_phrase_sync_download.gz` 等） |
| `ContextAuxModel/versions/1_1/context_aux_model/` | `SAMICORE`（语音上下文） | `ner_model/`、`cppjieba_dict/`、`pinyin_dict/` |
| `ASRContext/context.db` | `SAMICORE`（链接 `sqlcipher`，运行时从钥匙串读 `context_db_device_secret`） | `modify_pair` 和 `user_word` 两张表 |

### 更新频率、超时与重试参数

下表只写二进制里能直接看到的常量；未发现固定周期的条目不作推测。

| 机制 | 默认周期 / 保留期 | 触发时机 | 超时与重试（二进制常量） |
| :--- | :--- | :--- | :--- |
| `CloudDictManager`（敏感词） | `7,200,000 ms`（2 小时）；可被 `cloud_dict_check_interval`（秒）覆盖 | 拼音/英文/五笔/笔画 `OnFinishInput()` 后检查 | `pull` 和 `download` 各最多 **4 次**（`attempt={}/4`）；请求结构超时初值 `3,000 ms`（不确定主程序网络层是否覆盖） |
| `SyncTaskManager`（用户词典） | `7,200,000 ms`（2 小时） | 账号加载、状态变化与定时触发 | 控制请求 `5,000 ms`；上传/下载 `180,000 ms`；手动同步 `30,000 ms` |
| `CommonPhraseSyncTaskManager`（常用语） | `7,200,000 ms`（2 小时） | `AccountOrDictLoaded`、`CloudVersionUpdated`、`ScheduleSync` | 版本/推送/拉取超时 `5,000 ms`（有失败重试计数） |
| `ASRContext/context.db` 清理 | 默认 **30 天**（`CleanModifyPair` / `CleanUserWord`） | 清理任务调用 | — |
| `tryUploadUserWords()` | 二进制中未见固定秒数（取决于运行状态） | 输入法失活 / 会话结束 | — |
| 随包 `OimeEngineResources.bundle` | 随客户端发版更新 | 安装 / 升级 `.app` | — |
| `acllm_context_model_mac` | 随服务端返回的新版本更新 | 离线模型下载/更新流程 | 见[CDN 直链与防火墙规则](../OFFLINE_MODEL_DOWNLOAD.md) |

## 分析样本与说明

- 样本：`DoubaoImeInstaller_v1020102_release_20261223_173313_9baf16f6.zip`（207,109,696 B）、`OimeEngine`（SHA-256 `6ab029cc2062d545722c77ec01bb5457c0744e75725991e18781ba4ec91158ca`）、`OimeCommon`（SHA-256 `a2fb8607f7fe0b8f43061fc1b65d6cca4285dbc82e20a06e41aece5d5648d893`）以及官方 CDN `acllm_context_model_mac` `1.1`（MD5 `32c387bc13445d1b020077c168c0d2c9`）。
- 本文档只做了只读静态检查（未在 macOS 真机抓包）。服务端实际返回的 `cloud_dict_check_interval` 数值、`/api/v2/cloud_dict/pull` 实际返回内容、`WaveAccountSync` 和 `tryUploadUserWords()` 运行时的具体间隔、`ASRContext/context.db` 在真机上的 SQLCipher 建库参数，本文档不作判断。
