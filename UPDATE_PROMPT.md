# 版本更新复用 Prompt

豆包输入法 macOS 发新版时，复制下面的 Prompt 交给 AI Agent，配合 [AI Agent 维护指南](AGENTS.md) 完成全流程更新。

````markdown
使用本机最新安装的 `/Library/Input Methods/DoubaoIme.app` 和 `~/Library/Application Support/DoubaoIme/`，检查仓库全部结论并同步 `main` 分支、`macos_<VERSION>` Tag 和 GitHub 仓库描述。

先完整阅读并严格遵守根目录的 `AGENTS.md` 和 `PRIVACY.md`，按下列步骤执行：

1. 运行 `python3 scripts/inspect_installation.py`，根据 `diff_vs_repo`、`bundle_scan` 和 `local_models` 判断是只有主程序更新，还是模型、容器或架构有变化（不要漏扫 `Applications/`、`Frameworks/` 以及未下载的新模型名称）。
2. 运行 `python3 model-analysis/verify_container.py --all`、`python3 model-analysis/extract_model.py --all --verify-only` 以及 `python3 lexicon-analysis/verify_lexicon.py --self-test`、`python3 lexicon-analysis/verify_lexicon.py`（有新模型或词典变化时先解包到 `.local-data/`）。模型没变就保留原有哈希；容器、密钥派生、词典混淆或架构变了，先分析清楚再改脚本和配置。
3. 按需运行 `--write-runtime-markers` 和 `--write-packed-layers` 刷新数据，检查 `OimeEngineResources.bundle` 和 `acllm_context_model_mac` 有没有变化，并同步全部文档、`lexicon-analysis/`、索引、架构图与 `MODEL_HISTORY.md`（按 `AGENTS.md` 和 `MODEL_HISTORY.md` 规则更新；核心文档只保留当前版本结论）。
4. 改完运行 `python3 scripts/validate_repo.py --verify-local`，再用 `git grep` 确认没有旧版本号、旧 SHA-256 或失效符号残留。
5. 以 `Anonymous <anonymous@invalid>` 按 Conventional Commits 提交到 `main`，打带注释 Tag `macos_<VERSION>`，推送 `main` 和 `refs/tags/macos_<VERSION>`，并更新 GitHub 仓库描述（写清楚当前版本和主要分析内容，不提旧版本）。
````
