# AI Agent 维护指南

本仓库记录豆包输入法 macOS 离线语音模型、词表/微模型混淆解密、联网接口与防火墙规则的静态分析结果和验证工具。每次客户端发新版时，由 AI Agent 配合仓库脚本完成检查和更新。可复制使用的 Prompt 见 [UPDATE_PROMPT.md](UPDATE_PROMPT.md)。

## 基本原则

1. `main` 分支的核心文档（`README.md`、`OFFLINE_MODEL_DOWNLOAD.md`、`CONTAINER_AND_DECRYPTION.md`、`LEXICON_ANALYSIS.md`、`ARCHITECTURE_COMPARISON.md`）只写当前最新版本的事实和结论，不堆叠跨版本对比过程；历史变化统一记在 `MODEL_HISTORY.md`（`README.md` 只留最近 5 代简表），旧版本完整内容保存在 Git Tag（例如 `macos_1.1.0`）。
2. 所有修改以本机 `/Library/Input Methods/DoubaoIme.app` 和 `~/Library/Application Support/DoubaoIme/` 的实际结果为准。模型没变时只重跑校验，不改已有哈希。
3. 扫描范围覆盖整个 `.app` 包（含 `Applications/`、`Frameworks/`）和本地数据目录，注意排查新增模型、容器格式、推理框架（MNN、CoreML、MLX、ONNX 等）、拆分动态库、词典资源（含 `OimeEngineResources.bundle`）以及新域名。
4. 遵守 [PRIVACY.md](PRIVACY.md) 约定：不提交模型权重、容器源包、应用二进制或 `.local-data/`。文档与 JSON 里的本机主目录统一写成 `~`。Git 提交作者必须为 `Anonymous <anonymous@invalid>`。
5. 行文直接、好懂、简洁，说人话，少用黑话和套话。

## 标准更新步骤

1. 读取本机应用指纹、安装包扫描结果和差异：

   ```sh
   python3 scripts/inspect_installation.py
   ```

   重点看输出里的 `diff_vs_repo`、`bundle_scan` 和 `local_models`：
   - 如果只更新了主程序、模型没变：只更新应用指纹、运行时标记、版本号和架构图标题，并按 [MODEL_HISTORY.md](MODEL_HISTORY.md#更新规则) 扩展适用客户端范围和记录行。
   - 如果模型、容器或推理架构变了：先分析变化部分，再更新解包脚本、`model-config/`、`model-analysis/CONTAINER_AND_DECRYPTION.md`、报告 JSON、`comparison/ARCHITECTURE_COMPARISON.md`、架构图，并按 [MODEL_HISTORY.md](MODEL_HISTORY.md#更新规则) 更新总览和对应分表。

2. 校验本地离线模型和随包词典，需要时解包或刷新扫描数据：

   ```sh
   python3 model-analysis/verify_container.py --all
   python3 model-analysis/extract_model.py --all --verify-only
   python3 lexicon-analysis/verify_lexicon.py --self-test
   python3 lexicon-analysis/verify_lexicon.py
   python3 lexicon-analysis/extract_lexicon.py --verify-only
   ```

   第一次提取新模型或词典时，去掉 `--verify-only` 解包到 `.local-data/`。需要同步 `comparison/runtime-markers.json` 或 `comparison/packed-mnn-layers.json` 时运行：

   ```sh
   python3 scripts/inspect_installation.py --write-runtime-markers
   python3 scripts/inspect_installation.py --write-packed-layers
   ```

3. 同步 `environment.json`、`README.md`、`MODEL_HISTORY.md`、`OFFLINE_MODEL_DOWNLOAD.md`、`FILE_INDEX.md`、`model-analysis/CONTAINER_AND_DECRYPTION.md`、`lexicon-analysis/LEXICON_ANALYSIS.md`、`lexicon-analysis/bundled-lexicon-inventory.json` 与 `comparison/ARCHITECTURE_COMPARISON.md`。如果版本号、模型列表或数据流有变化，先改 `diagrams/doubao-asr-architecture.dot` 并重新生成图片，再核对 `diagrams/README.md` 里的像素尺寸：

   ```sh
   dot -Tpng diagrams/doubao-asr-architecture.dot -o diagrams/doubao-asr-architecture.png
   ```

4. 提交前运行检查脚本，确认全部输出 `[OK]`：

   ```sh
   python3 scripts/validate_repo.py --verify-local
   ```

5. 用 Conventional Commits 提交到 `main`（作者 `Anonymous <anonymous@invalid>`），打带注释 Tag 并推送：

   ```sh
   git tag -a macos_<VERSION> -m "macos_<VERSION>"
   git push origin main refs/tags/macos_<VERSION>
   ```

   推送后检查并更新 GitHub 仓库描述，覆盖当前版本和主要分析内容，不提旧版本：

   ```sh
   gh repo view --json nameWithOwner,description
   gh repo edit --description "<仅描述当前版本与主要分析范围，不提旧版本>"
   ```

## 脚本与 Agent 分工

- 脚本负责确定性工作：读取指纹、扫描全包字符串、生成 `runtime-markers.json` 和 `packed-mnn-layers.json`、FLUTE 容器校验解包、随包词典校验与 `GeneralTrie` 解码，以及 JSON、链接、索引、隐私和版本号一致性检查。
- Agent 负责分析与写作：分析新模型或新格式变化、更新文档、调整架构图，以及写提交信息和仓库描述。
