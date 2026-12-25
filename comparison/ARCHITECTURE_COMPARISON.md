# 1.2.1 模型结构与公开语音模型对比

本文档基于 `1.2.1` 的[专业版配置](../model-config/pro-config.yaml)、[通用版配置](../model-config/general-config.yaml)、`.packed` 图结构和主程序中的字符串标记，说明本地离线模型的结构以及它与公开语音模型的区别。

## 核心结论

- 本地模型与 Seed-ASR / AcLLM 是同一条技术路线：Conformer 声学编码器接带上下文的音频条件 LLM 解码器（支持对话历史、光标上下文、热词与纠错提示），裁剪后放在端侧离线运行。
- 本地模型和 `efeslab/LiteASR` 不是同一种架构。LiteASR 对 Whisper 编码器做 SVD 低秩压缩；本地模型用 80 维 fbank、24 层 Conformer、GPT 风格解码器，运行在 MNN 和 Panther 上。`LiteASRP_*` 和 `LiteASRm_*` 只是名称相近。
- 本地模型也不同于豆包实时语音模型：包里只有 VAD、特征提取、ASR 编解码和转写 Prompt，没有语音合成部分。

## 专业版与通用版结构对比

`1.2.1` 通过 `AsrContextExecutor` 和 `IntegrationEngineCreator` 运行 MNN `.packed` 离线模型，两套模型共用 `tail_vad_probe`（10 帧尾静音快速检测）、`rag_words`（热词注入）和 18.5 s 分段上限。具体差异如下：

| 对比项 | 专业版（`acllm_pro_model_mac` 1.5） | 通用版（`acllm_general_model_mac` 1.8） |
| :--- | :--- | :--- |
| 配置代号 | `LiteASRP_v1.2.0_7` | `LiteASRm_v1.0.1_5` |
| 源包大小 | 1.48 GB（FLUTE v3） | 463 MB（FLUTE v2） |
| 权重共享 | `share_weight: false`（流式与非流式完全分开） | `share_weight: true`（共用主体权重） |
| 非流式音频输入 | 独立 `nonstream_feature_extractor`，直接输入 `fbank` | 复用流式输出的 880 维音频特征（`audio_proj`，4 倍下采样） |
| 运行设备 | 流式跑在 `cpu`，非流式跑在 `metal` | macOS 流式编码用 `metal`、解码用 `cpu`，非流式全用 `metal`；Android 配置 `hexagon` |
| 解码器与图结构 | `stream.packed` 12 层、`nonstream.packed` 29 层（都内嵌 `.mnn` 与 RoPE） | `stream.packed` 12 层解码与编码器 `0..15` 层，`no_stream.packed` 含编码器 `16..23` 层（共 24 层 Macaron Conformer） |
| 非流式最大 Token | `256` | `1000` |
| Prompt 模板 | `lr_context`、`default` | `lr_context`、`default`、`bot_context` |

## 与 efeslab/LiteASR 的区别

对照 [LiteASR 提交 `da5be85`](https://github.com/efeslab/LiteASR/tree/da5be85382a6fc22245803c18c820b5c1b049ef8) 和公开模型 `lite-whisper-large-v3-turbo`（配置摘录见[公开模型与论文参考](public-references.json)）：

| 对比项 | 豆包输入法本地模型（`1.2.1`） | LiteASR（`lite-whisper-large-v3-turbo`） |
| :--- | :--- | :--- |
| 声学特征 | 16 kHz、80 维 fbank + CMVN | 128 维 mel |
| 音频编码器 | 24 层 Conformer（Macaron FFN、Depthwise Conv、RoPE） | 32 层 Whisper Transformer 编码器 |
| 解码器 | 流式 12 层 + 非流式上下文 29 层（专业版） | 4 层 Whisper 解码器 |
| 压缩方式 | 量化（QW4 / W4A8）、融合算子、共用权重（通用版） | 校准激活 PCA 与 SVD 低秩分解（用 `weight1` / `weight2` 替换线性层） |
| 上下文支持 | 对话历史、光标前后文、热词、纠错记录、ITN 与语气词标注 | 标准 Whisper 转写，主要压缩编码器 |
| 运行时 | `flute`、MNN（`.mnn` 打包在 `.packed` 内）与 Panther Lite（VAD） | PyTorch、Transformers 与 Triton |

## 与 Seed-ASR 及 AcLLM 的对应关系

[Seed-ASR 论文 v1](https://arxiv.org/html/2407.04675v1) 提出了 Audio-conditioned LLM（AcLLM）架构，论文摘要提到已用于豆包语音识别；[Seed-ASR 官方演示页](https://bytedancespeech.github.io/seedasr_tech_report/)里的上下文字段和本地 `config.yaml` 中的 Prompt 占位符一致：

| 对比项 | Seed-ASR 论文与演示 | 豆包输入法 `1.2.1` 本地模型 |
| :--- | :--- | :--- |
| 音频编码器 | LUISE（约 2B 参数，32 层 Conformer） | 24 层 Conformer（端侧缩小版） |
| 语言模型 | 数百亿参数 MoE | 端侧小模型（专业版整包 1.48 GB，通用版 463 MB） |
| 对话与角色上下文 | 对话历史、角色名称与设定、修改记录 | `@@DIALOG@@`、`@@BOT_NAME@@`、`@@BOT_DESC@@`、`@@USER_MODIFY@@` |
| 输入法上下文 | 音频结合上下文转写 | 额外加入光标前后文 `@@CUR_CONTEXT@@`、`@@HOTWORDS@@` 与 `rag_words` |

## 与豆包实时语音模型的区别

[豆包实时语音模型](https://seed.bytedance.com/en/blog/doubao-realtime-voice-model-is-available-upon-release-high-eq-and-iq)面向端到端语音对话，包含语音到语音和语音合成能力；豆包输入法本地模型只做语音转文字（ASR），没有声码器或语音合成模块。

## 原始数据

- 模型配置：[专业版配置](../model-config/pro-config.yaml) · [通用版配置](../model-config/general-config.yaml) · [ASR fbank 参数](../model-config/asr/feature_extractor/fbank.conf)
- 扫描记录：[主程序字符串标记](runtime-markers.json) · [`.packed` 内嵌 `.mnn` 与层索引](packed-mnn-layers.json)
- 公开资料：[仓库与论文链接](sources.json) · [LiteASR 与论文摘录](public-references.json)
