# HANDOFF — 当前进度总览（2026-09-26）

> 给下一个会话快速接手。上一会话的对话历史已因 token 上限截断，本文件把散落的状态串起来。
> 用户：Beijia Qin（秦贝佳），浙江大学光电科学与工程学院硕士生，正在申请海外 PhD（颜色科学 / 计算成像 / 视觉感知 / 皮肤色方向）。

---

## 一、任务线总览

| # | 任务 | 状态 | 关键文件 |
|---|---|---|---|
| 1 | 110 封套磁回信：分类 + 回信草稿 | 草稿已写完，待用户确认占位符后发送 | `_未回复回信_按时间倒序.md`、`_回信草稿_A/B/C_*.md` |
| 2 | color-related 论文收集（Crossref 匹配 + 下载 PDF） | 大部分完成，5 篇 PDF 遗留 | `_rayson_report.json`、`_rayson_meta.json` |
| 3 | FOSE 奖学金申请表（Nottingham / Guoping Qiu 方向） | 填表中 | `_fill_fose.py`、`_fose_template.md` |
| 4 | deepskin 渲染对比 / KNN 诊断（技术） | 已闭环 | `HANDOFF_compare_phase12.md`、`HANDOFF_lut3d_knn_diagnosis.md` |

---

## 二、任务 1：套磁回信（最优先，时间紧）

**背景**：邮箱主题含 "Inquiry Regarding" 的未回复回信共 **110 封**，已按「高优先 / 需回答 / 加微信 / 婉拒 / 无需回复」分类完毕。

- 分类清单：`_未回复回信_按时间倒序.md`（含每封发件人、邮箱、时间、原文要点）
- 完整原文：`_unanswered.json`、`_unanswered_summary.txt`

**草稿已写好**，分三份：
- `_回信草稿_A_高优先级.md`（12 封：李重仪/南开、Donald Miller、Bruce Lu、Gustavo Carneiro、Xiatian Zhu、CVLab UAEU、Peyman Milanfar 等）
- `_回信草稿_B_需回答问题.md`（17 封：问资金来源/动机/申请方式的）
- `_回信草稿_C_加微信与致谢.md`（加微信名单 + 婉拒致谢模板 + 无需回复清单）

**统一英文签名**（每封末尾）：
```
Sincerely,
Beijia Qin
Master's Student, College of Optical Science and Engineering, Zhejiang University
Email: kenzie123@foxmail.com | 22330091@zju.edu.cn
Phone: (+86) 19883162352
```

### ⚠️ 待办（发信前必须由用户确认）
1. **资金来源口径**：多封草稿里留了 `【】` 占位符，核心是同一个问题——CSC / 院校奖学金 / 自费？**需用户先给一个统一口径**。
2. **Cardiff（Yukun Lai，B6）CSC 截止 11 月 3 日**，时间最紧，优先处理。
3. 个别个性化确认：是否与意大利同事合作过（B8）、是否接受自费（B13/B4/B7）、是否愿意走农学学位 + 1 年 research student（B2）。
4. C 组「加微信」直接添加（微信号已在表内，备注 "Beijia Qin from ZJU, PhD inquiry"），不必发正式邮件。

---

## 三、任务 2：论文收集（5 篇 PDF 遗留）

**背景**：按主题 A/B/C 三组收集 color / diffusion / 3D 相关论文，流程 = 标题 → Crossref 匹配 DOI → 定位可下载 PDF → 下载。

- 进度表：`_rayson_report.json`（`[id, title, status, filename]`）
- Crossref 元数据：`_rayson_meta.json`（每组 `best_doi` / `pdfs` / `is_oa`）

**待处理（PDF 未到手）**：
| ID | 标题 | 状态 |
|---|---|---|
| A01 | Steering Diffusion Models via Color-Activating Noise Patches… | UNRESOLVED |
| A02 | GenColor: Generative and Expressive Color Enhancement… | UNRESOLVED（Crossref 已命中 sim=1.0，但 `is_oa=false`，无公开 PDF） |
| B02 | Personalized Image Editing in Text-to-Image Diffusion Models | UNRESOLVED（最佳匹配是 SINE，sim=0.826） |
| C03 | SeHDR: Single-Exposure HDR Scene Reconstruction… | UNRESOLVED |
| C10 | A Hyperspectral Space of Skin Tones for Inverse Rendering… | FAIL HTTP 405 |

> 注意：`_rayson_meta.json` 里的 `done=true` 只表示「Crossref 匹配完成」，不等于「PDF 已下载」。以 `_rayson_report.json` 的 status 为准。

**建议下一步**：A02/B02 等 `is_oa=false` 的，可尝试 arxiv 直接搜标题 / Semantic Scholar / 作者主页；C10 的 HTTP 405 需换下载方式（可能需 cookies 或换镜像）。

---

## 四、任务 3：FOSE 申请表（Nottingham / Guoping Qiu）

- 目标 docx：`D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\documents\FOSE_Application_BeijiaQin_AgenticISP.docx`
- 填表脚本：`_fill_fose.py`（用 python-docx 往表格单元格写「Agentic ISP Tuning」相关内容）
- 模板参考：`_fose_template.md`（FOSE PhD Scholarship Application Form 的纯文本版）

> 具体填到哪一张表、还剩哪些字段，需打开 docx 核对；`_fill_fose.py` 里已从 Table 2 开始填。

---

## 五、任务 4：技术渲染（已闭环，勿重做）

- phase1 vs phase2 LUT 对比：`HANDOFF_compare_phase12.md`（已出 xlsx 报告）
- lut3d KNN 差异诊断：`HANDOFF_lut3d_knn_diagnosis.md`（根因定位到 KD-tree 第 8/9 近邻边界，207 像素差异，视觉不可见，已定方案 B「接受差异」）

---

## 六、给下个会话的接手顺序建议

1. 先问用户：**资金来源统一口径**（CSC / 自费 / 院校奖学金）——这是回信任务的卡点。
2. 让用户过一遍 `_回信草稿_A/B/C` 的 `【】` 占位符，逐封补全后即可发送。
3. 论文收集的 5 篇 PDF，按 §三 换源重试。
4. FOSE 表格继续用 `_fill_fose.py` 填，或按需新增字段。

> 说明：`deepskin/` 根目录下有大量 `_*.py` / `_*.sh` 临时脚本（诊断、探测、下载等），大多是过程性产物，任务完成后可清理，但建议保留 `_verify_knn_tie.py` 与 `_rayson_meta.json`（含硬编码参考值，便于复现）。
