# 词表格式演示样本

本目录存放豆包输入法 macOS `1.2.1`（`1020102`）中部分词表的少量格式演示样本（共 17 个文件，合计 23,028 B），用于快速了解各词典导出后的字段和编码。仓库不提供完整词典文件；如需在本地生成全量文件，运行 `python3 lexicon-analysis/extract_lexicon.py`（输出到 `.local-data/extracted-lexicon/`）。

取样规则如下：

- 记录数不少于 500 条的词表取前 100 行。`sys.tsv` 例外，取前 30 行 ASCII/数字条目和前 70 行多字中文条目，方便同时看到两类数据。
- 记录数少于 500 条的词表最多取 20 行（`sys_emailaddress.txt` 共 15 行，仅取 5 行），避免收录整份原表。

## 随包词典样本（`OimeEngineResources.bundle`）

| 样本文件 | 采样 / 总条数 | 来源编码 | 列格式 |
| :--- | ---: | :--- | :--- |
| [field.tsv](field.tsv) | 100 / 899,317 | `DecryptChar16` | `词\t词频\t标记\t音节 ID` |
| [sys.tsv](sys.tsv) | 100 / 791,536 | 明文 `c2id` 查表 | `词\t词频\tmeta_u32\t音节 ID` |
| [sys_big_dict.tsv](sys_big_dict.tsv) | 100 / 537,480 | `DecryptChar16` | `词\t词频\t音节 ID` |
| [asr_ngram_dict.txt](asr_ngram_dict.txt) | 100 / 310,388 | 明文 UTF-8 键 | `N-gram 键` |
| [english_sys.txt](english_sys.txt) | 100 / 144,357 | 明文 ASCII | `英文词键` |
| [extension.tsv](extension.tsv) | 100 / 22,916 | `DecryptChar16` | `词\t词频\t音节 ID` |
| [incorrect_syllable.tsv](incorrect_syllable.tsv) | 100 / 6,308 | 明文 UTF-16LE | `错误音节 ID\t词\t词频\t附带字段` |
| [sys_poem_gram.txt](sys_poem_gram.txt) | 100 / 5,966 | 明文 UTF-16LE | `诗句键` |
| [follow_dict.txt](follow_dict.txt) | 100 / 5,510 | 明文 UTF-16LE | `联想触发键` |
| [asr_char_error_dict.tsv](asr_char_error_dict.tsv) | 100 / 661 | 明文 UTF-16LE | `原词\t替换词\t权重` |
| [quantifier.txt](quantifier.txt) | 20 / 335 | 明文 UTF-16LE | `量词键` |
| [asr_modify_exempt_word.txt](asr_modify_exempt_word.txt) | 20 / 251 | 明文 UTF-32 AC Trie | `豁免词` |
| [sys_url.txt](sys_url.txt) | 20 / 109 | 明文 ASCII | `网址补全键` |
| [sys_emailaddress.txt](sys_emailaddress.txt) | 5 / 15 | 明文 ASCII | `邮箱后缀键` |

## 上下文辅助包文本样本（`acllm_context_model_mac` `1.1`）

| 样本文件 | 采样 / 总行数 | 原包路径 | 列格式 |
| :--- | ---: | :--- | :--- |
| [context_aux/jieba.dict.utf8](context_aux/jieba.dict.utf8) | 100 / 348,981 | `cppjieba_dict/jieba.dict.utf8` | `词 词频 词性` |
| [context_aux/hzpy-utf8.txt](context_aux/hzpy-utf8.txt) | 100 / 26,851 | `pinyin_dict/hzpy-utf8.txt` | `汉字,拼音,声母,韵母,Unicode,标志`（保留原文件 UTF-8 BOM） |
| [context_aux/simplified2traditional.txt](context_aux/simplified2traditional.txt) | 100 / 2,473 | `pinyin_dict/simplified2traditional.txt` | `简体十六进制码位 繁体十六进制码位` |

## 未收录样本的词表与原因

- `sensitive_word.dat`（44,223 条）：出于合规与安全考虑不存放敏感词样本。本地可运行 `python3 lexicon-analysis/extract_lexicon.py --only sensitive_word.dat` 查看。
- 6 份定制头二进制词典（`syllable.dat`、`sys_bigram.dat`、`correct.dat`、`sys_bihua.dat`、`emotion_pic_dict.dat`、`wubi86_sys.dat`）、4 份 OpenCC MARISA 字典、8 份 `.micro` / `.bin` 微模型与 6 份 `#mdl#2#` NER 模型：不是 `GeneralTrie` 或纯文本格式。
- `cppjieba_dict/hmm_model.utf8`（34 行）：单行最长 186,681 字符，不适合按行截取样本。
- `cppjieba_dict/user.dict.utf8`（4 行）与 `ner_model/user.txt`（6 行）：原文件本身只有数行，不直接收录完整文件。
