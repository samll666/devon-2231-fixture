---
name: codex-team-workflow
description: 云端反重力与 Sol/Codex 双 agent 团队流程、ask-sol 派活脚本、模型分工与恢复自检规则。
---

# codex-team-workflow（云端 + Plus 优化版）

## 持久化文件
- 团队规则：本仓库 `.gemini/GEMINI.md`。
- GPT 提示词编译技能：本仓库 `.gemini/config/skills/gpt-prompt-architect/SKILL.md`。
- 派活脚本：本仓库 `.gemini/config/skills/codex-team-workflow/scripts/ask-sol`。

## 恢复步骤
1. 将 `.gemini/GEMINI.md` 复制到 `~/.gemini/GEMINI.md`。
2. 将 `.gemini/config/skills/` 复制到 `~/.gemini/config/skills/`。
3. 将脚本复制到 `~/.local/bin/ask-sol`，`chmod +x ~/.local/bin/ask-sol`。
4. 检测 CLI：`command -v codex`；检测登录：`codex login status`；检测脚本：`bash ~/.local/bin/ask-sol --check`。
5. CLI 缺失时安装官方 Codex CLI；登录缺失时按设备码流程让用户完成 ChatGPT Plus 授权；脚本缺失先按上面步骤恢复。
6. 三项通过后，才允许按 GEMINI.md 流程派给 Sol；任一缺失，停止派活并列出缺失项、命令报错和恢复方式。

## 模型分工
- 总指挥：Gemini 4 Neon High。
- 执行与终审默认：`gpt-6.2-sol`，reasoning effort `xhigh`。
- 最难局部子模块可切 `gpt-6.2-astra`；脚本当前以本机 `ask-sol` 原文为准，未实现的 astra 参数不要伪造。
