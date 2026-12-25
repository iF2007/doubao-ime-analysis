# 收录范围、隐私与使用限制

## 公开与排除内容

| 内容 | 是否收录 |
| :--- | :--- |
| 分析文档、FLUTE v2/v3 与词典校验解密脚本、仓库检查脚本 | 公开 |
| 离线模型配置文件（`pro-config.yaml`、`general-config.yaml`、`fbank.conf`） | 公开 |
| FLUTE v3 固定根种子（`flute-v3-seed.bin`）、模型校验报告与词表文件清单 JSON | 公开 |
| 结构扫描数据、架构图与公开资料链接 | 公开 |
| 加密模型源包、解包权重（`.packed`、`.pthlite`、`.mnn` 等）与完整词典原文件（`.dat`、OpenCC、`context_aux` 原包等） | 不提供 |
| `lexicon-analysis/samples/` 中的少量格式演示样本（每表最多 100 行，不含 `sensitive_word.dat`） | 公开 |
| 应用二进制、动态库、内存转储与 LuLu 个人配置备份 | 不提供 |

`flute-v3-seed.bin` 只用来验证 FLUTE v3 容器格式，和任何用户账号无关。本地解包结果放在 `.gitignore` 忽略的 `.local-data/` 目录里。

## 身份与路径脱敏

- Git 提交作者固定为 `Anonymous <anonymous@invalid>`，不包含真实姓名或邮箱。
- 文档和 JSON 报告里的本机主目录统一写成 `~`，脚本运行时用 `Path.home()` 动态获取。

## 使用限制

- 所有分析都基于本机合法获取的客户端、离线模型与随包词典，不对远程服务端做未授权探测、绕过或干扰。
- `verify_container.py`、`extract_model.py`、`flute-v3-seed.bin`、`verify_lexicon.py` 和 `extract_lexicon.py` 只用于本地格式验证和完整性检查，不要用于商业集成或二次分发权重和词库。
- [CDN 直链与 LuLu 规则](OFFLINE_MODEL_DOWNLOAD.md) 中的官方地址只用于个人离线部署和防火墙测试，不要高并发下载、批量抓取或镜像分发。
- 本项目与相关厂商无关；如果权利方认为有不当内容，请通过 Issue 反馈，确认后会及时处理或移除。
