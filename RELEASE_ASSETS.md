# 大文件与 Release 附件说明

本仓库用于把代码、需求文档、图纸、报告和验证脚本交给云端 Antigravity / 其他 AI 续做。体积较大的原始模型、扫描网格、照片视频包和 STEP 快照不放在普通 Git 提交里，统一挂到 GitHub Release 附件。

## 本地目录与发布后的对应关系

### `git_release_assets/`（暂存目录，发布时作为 Release 附件上传）

| 本地文件 | Release 建议命名 | 用途 |
|---|---|---|
| `git_release_assets/DEVON-2231-1-104.obj` | `DEVON-2231-1-104.obj` | 原始 OBJ 扫描网格，约 395 MB |
| `git_release_assets/devon_2231_mesh_1to1_nocord.stl` | `devon_2231_mesh_1to1_nocord.stl` | 已剥除电源线并标定到 1:1 的 STL，约 175 MB |
| `git_release_assets/sander_1to1_slices.json` | `sander_1to1_slices.json` | 1:1 切片轮廓数据，约 16 MB |
| `git_release_assets/photos_videos_archive.zip` | `photos_videos_archive.zip` | 43 张产品照片和 2 个视频，约 125 MB |
| `cad_models_snapshot/` | `cad_models_snapshot.zip` | 当前 8 个 STEP 模型快照，约 5.2 MB |

### 云端 AI 拿到仓库后应做的事

1. 先读取 `00_提需求交接说明.md`、`specs/cad_contract_v2.md`、`交付说明_README.md`。
2. 从 Release 下载所需附件，不要要求用户通过聊天窗口逐个上传大文件。
3. 大网格模型不要把原始二进制内容输出到对话；用脚本本地采样、切片、计算偏差和干涉，只返回图片、JSON 报告和文本日志。
4. 当前 `cad_models_snapshot/` 里的机身 STEP 仍是近似体，不能视为最终 1:1 完成件。

## 为什么不用 Git LFS 存这些文件

- OBJ 395 MB、STL 175 MB，已经接近或超过 GitHub 对 LFS 单文件和存储配额的限制；
- 这些原始网格只作为本次建模基线，后续迭代生成的是新的 STEP 和小报告；
- Release 附件不进入 Git 历史，仓库克隆体积小，适合云端 AI 快速拉取代码和上下文。

如果后续有频繁迭代的二进制模型，可以再把需要版本化的小尺寸派生模型切到 Git LFS；当前基线大文件优先走 Release。
