# 富贵码 · 工具脚本总索引（给 AI 的脚本地图）

> **先查这里，再动手。** 本目录的脚本已经覆盖「改源表 → 重建 → 校验 → 评测 → 核对文档数字 → 同步 Rime → 打包发布」全流程；
> 遇到对应需求直接复用下表的现成脚本，**不要现场另写一个同类脚本**。新增脚本时必须同时更新本文件。

## 目录里还有什么

- `tools/data/`：外部底稿与缓存（`8105.tsv`、`ids.txt`、`ZRM-wanxiang.txt`、`常见整取排除.txt`、`strokes_cache/`）。
- `tools/chaifen/`：生成的拆解提示归档（三列版 + Rime 用一列版），由生成器写出，不手改。
- `tools/changes/`：每批字块调整的 JSON 变更单（喂给 `apply_change_order_to_source_tables.py`）。
- `tools/reports/`：按需输出的报告/差异文件（如 `--diff-out`、`--tsv` 的落点）。
- 真源与清单：`docs/09-块体系/` 下的 `块表.tsv`、`字表.tsv`、单字补码清单.tsv 及块体系清单（双码清单 / 生僻例外清单 / 例字对照 / 补充块表）。

## 脚本清单

| 脚本 | 一句话用途 | 读 / 写 | 什么时候用 |
|---|---|---|---|
| `apply_change_order_to_source_tables.py` | 执行 JSON 变更单，增/改/删块表、字表、单字补码清单行与常见整取排除清单；**唯一允许改真源表的入口** | 读 JSON 变更单；写块表/字表/单字补码清单/排除清单 | 要改块表/字表/单字补码时（先写 `tools/changes/第XX批-*.json`，先 `--dry-run` 再实跑）；不要手改真源 TSV |
| `build_code_table_and_decomposition_hints.py` | 生成器：按规则卡 + 两本真源表 + 单字补码清单 + IDS 批量产出码表、争议字清单、三列/一列拆解提示 | 读真源表、单字补码清单与 `tools/data/`；写 `码表/` 与 `tools/chaifen/` | 改完源表/生成规则后；一般由 `rebuild_all_outputs_and_show_git_diff.py` 自动调用，也可单跑 |
| `build_lookup_table_markdown.py` | 生成仓库根目录的 `用户手册-拆字查询表.md`（纯查询表；前五区按块 笔画区 → 双码区 → 生僻区 → 变形区 → 常见区，第六区 单字双码区 按字） | 读 `块表.tsv` + 块体系清单（`双码清单` / `单字补码清单` / `生僻例外清单` / `例字对照` / `补充块表`）与生成器实拆统计；写 `用户手册-拆字查询表.md` | 改完块表/字表/单字补码清单后；一般由 `rebuild_all_outputs_and_show_git_diff.py` 自动调用 |
| `rebuild_all_outputs_and_show_git_diff.py` | **改完必跑的总入口**：校验源表 → 生成码表/提示 → 生成拆字查询表 → 全量校验 → 对比 git baseline 差异；`--eval` 另算评测，`--check-determinism` 复核两次生成逐字节一致 | 读真源表/生成器；写全部生成物；只读 git | 每次改完源表/生成器后（九步流程第③步） |
| `validate_source_tables_and_generated_outputs.py` | 只读校验：两本真源表与单字补码清单字段/取值/引用、生成器配置、码表与拆解提示产物一致性；`--check-rime` 另核对 Rime `chaifen.txt` | 只读，不改文件 | `rebuild_all_outputs_and_show_git_diff.py` 自动调用；也可单独 `--sources-only` 快速查源表 |
| `evaluate_code_table_and_write_eval_report.py` | 按《评测口径》跑纯双拼 / 自然码 / 富贵码三套对照（静态重码族 + 动态首选率 + 二字词基线），写出评测报告并检验阈值 | 读码表、`8105.tsv`、`ZRM-wanxiang.txt`、Rime 词库；写 `docs/02-设计流程/评测报告-v<版本>.md` | 改码/改拆法后（`rebuild_all_outputs_and_show_git_diff.py --eval` 会自动调），确认四条阈值仍达标 |
| `compute_stats_and_check_doc_numbers.py` | 从源表/码表/评测报告现算统计值，扫描现行 md 文档，列出「旧数字 / 旧版本号」所在文件:行号与应改值 | 只读，不改文件；有待更新位置时退出码 1 | 改完码表或文档后（九步流程⑦），按报表去更新文档正文 |
| `convert_code_table_to_all_pinyin_layouts.ps1` | 把基准小鹤码表的字母按目标方案声母键位转换，刷新 `派生码表/` 下 9 个声母组（16 个方案）；`-Check` 只读复核一致 | 读基准码表；写 `派生码表/` | 基准码表改动后必跑 `-All` 再 `-Check`；打包发布脚本也会调用；交互菜单仅维护者用 |
| `export_client_aux_tables.py` | 把 `派生码表/` 的 9 个声母组导出成第三方输入法客户端能直接导入的码表：`客户端码表/码圈/码圈-富贵码-v<版本>-<组>.tsv`（`字<TAB>小写码`，同字多码多行）与 `客户端码表/清风/清风-富贵码-v<版本>-<组>.txt`（`字=小写码`）；带格式与 4 MiB 上限校验 | 读 `派生码表/`；写 `客户端码表/` | 派生码表刷新后 / 升版本后跑一次（`python tools/export_client_aux_tables.py`），客户端码表只由它生成，不手改 |
| `export_decomposition_hints_to_rime.py` | 核对/同步拆解提示：三列归档 → 一列版 → Rime `lua/data/chaifen.txt`；`--write-onecol` 重写一列，`--sync-rime` 同步，`--deploy` 另调小狼毫部署 | 读三列提示；写一列提示 / Rime 数据 | 拆解提示有变化或需要同步/核对 Rime 时（只写文件，不提交 Rime 仓库） |
| `apply_fugui_aux.py` | 词库辅码替换：把 Rime 万象词库 8 本 pro 词库的辅码列从墨奇码批量换成富贵码（只改 `;` 后辅码，不动拼音/权重，幂等） | 读 `码表/富贵码-v0.10.txt`；写 Rime `dicts/*.dict.yaml` | 码表改动后同步 Rime 词库辅码（`%APPDATA%/Rime`，`--rime-dir` 可换目录） |
| `find_shape_twin_pairs_in_same_sound_same_code_groups.py` | 只读统计：找出同音同码族里「IDS 骨架相同、恰好差一个叶子、其余相同叶子 ≥ N 个」的形近字对（如 赢/嬴、颖/颍、班/斑） | 只读；可 `--tsv` 写出结果 | 排查同音重码中形状本身造成的近形混淆，判断哪些字值得补第二套判断码 |
| `query_used_blocks_and_char_codes.py` | 只读查询：查某部件实际被哪些拆解块用到（`--has`）、用量排行（`--list --top`）、单字码与拆解（`--char`） | 只读 | 查拆字/查码/核对某块是否真的在用 |
| `fuguima_shared_config_and_tsv_io.py` | 公共库：仓库路径常量、TSV 读写（保留原换行与字段顺序）、原子写入、哈希、封闭取值 | 被其他脚本 `import`，不单独运行 | 写/改其他脚本时复用它，不要另起一套路径与 TSV 读写 |
| `classify_strokes_into_seven_brush_types.py` | 笔画分类器：把单字中心线 + 轮廓数据分成七类笔画（横竖撇捺折钩点） | 被生成器 `import`，不单独运行 | 只在生成器「单侧未知笔画兜底」内部使用；不要另写笔画分类 |
| `package_and_publish_release_to_gitee_and_github.ps1` | 交互式定版发布：刷新派生表 → 按声母组打包 zip → 打 tag → 推 main 与 tag 到 Gitee/GitHub → 两边建 Release 并上传附件（支持 1 演练 / 2 只打包 / 3 定版发布 / 4 只发布续跑 / 5 覆盖附件） | 读仓库与远端令牌；写 `release/`、打 tag、推远端、调用 GitHub/Gitee API | 只在发版时由维护者手动运行；日常改码表不用它 |

## 典型工作流（按顺序）

1. **只查不改**：查字怎么拆 → `query_used_blocks_and_char_codes.py --char 字`；找脚本先看本文件。
2. **改字块/字表**：写 `tools/changes/第XX批-*.json` → `apply_change_order_to_source_tables.py ... --dry-run` → 去掉 `--dry-run` 实跑。
3. **重建与校验**：`rebuild_all_outputs_and_show_git_diff.py --check-determinism`，改码/改笔画再加 `--eval`。
4. **核对文档数字**：`compute_stats_and_check_doc_numbers.py --quiet`，按输出更新正文至「需更新 0 处」。
5. **刷新派生表**：`tools/convert_code_table_to_all_pinyin_layouts.ps1 -All`，再 `-Check` 复核一致；随后 `python tools/export_client_aux_tables.py` 重新导出 `客户端码表/`（码圈 / 清风）。
6. **同步 Rime / 部署**：`tools/export_decomposition_hints_to_rime.py --sync-rime`；词库辅码跑 `tools/apply_fugui_aux.py`；**只写本机 Rime 文件，不在 Rime 仓库 git commit / git push**（词库每次整份重写，提交推送会让仓库暴涨）；详见 `docs/02-设计流程/08-字块调整规矩.md` 与 `docs/03-考量/06-挂接与维护.md`。
7. **改版本号 / 发版**：先把全仓版本引用与码表文件名升到新版本并提交，再跑 `tools/package_and_publish_release_to_gitee_and_github.ps1`（交互选 3，按脚本提示填更新内容）。