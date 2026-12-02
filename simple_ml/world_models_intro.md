# 世界模型（World Models）导论

> 从"理解世界"到"预测未来"——AI 的下一个范式革命

---

## 目录

1. [什么是世界模型？](#1-什么是世界模型)
2. [核心范式：理解 vs 预测](#2-核心范式理解-vs-预测)
3. [历史脉络与里程碑](#3-历史脉络与里程碑)
4. [主要技术路线](#4-主要技术路线)
5. [代表论文清单（含 Full Title）](#5-代表论文清单含-full-title)
6. [应用领域](#6-应用领域)
7. [关键挑战与未来方向](#7-关键挑战与未来方向)
8. [推荐入门路径](#8-推荐入门路径)

---

## 1. 什么是世界模型？

"世界模型"（World Model）是当前 AI 领域最热门的前沿概念之一。简而言之，**世界模型是一个 AI 系统的"内部心理地图"**——它让 AI 能够像人类一样，在脑海中模拟世界的运作方式，预测行动的后果，并据此做出决策。

### 1.1 直观类比

| 人类能力 | 世界模型的 AI 对应 |
|:---|:---|
| 推门之前就知道门会怎么开 | 预测动作的物理后果 |
| 闭眼也能想象走过的路 | 内部表征空间推理 |
| 看到杯子边缘悬空就知道会掉 | 物理直觉 / 常识推理 |
| 棋手脑中模拟 5 步后的局面 | 多步规划与 rollout |
| 电影看一半猜出结局 | 时序预测与因果推断 |

### 1.2 形式化定义

一个世界模型通常由三个核心组件构成（Sutton 的 Dyna 框架，1991）：

- **感知模块（Perception / Encoder）**：将原始观测（图像、传感器数据）映射到紧凑的隐空间表示 $z_t$
- **动态模块（Dynamics / Transition Model）**：预测给定动作 $a_t$ 后下一时刻的状态 $\hat{z}_{t+1}$
- **预测 / 解码模块（Prediction / Decoder）**：从隐状态中预测奖励、未来观测或其他任务相关量

用数学语言：一个世界模型学习的是 **$p(z_{t+1}, r_t \mid z_t, a_t)$**，即"在当前状态下采取某个动作，下一步会变成什么样、能拿到多少奖励"。

---

## 2. 核心范式：理解 vs 预测

2024 年清华大学发布的综述 *"Understanding World or Predicting Future?"*（ACM Computing Surveys）提出了世界模型研究的 **两大核心功能**：

### 2.1 理解世界（Understanding）

- **目标**：构建对当前世界状态的内部表征，理解"世界现在是什么样的"
- **方法**：自监督表征学习、对比学习、JEPA（联合嵌入预测架构）
- **代表**：I-JEPA、V-JEPA、各类视觉基础模型
- **关键问题**：模型是否形成了关于物理规则、空间关系、因果结构的内部知识？

### 2.2 预测未来（Predicting Future）

- **目标**：从当前状态和可能动作出发，模拟未来可能发生的事件序列
- **方法**：视频预测、扩散模型、自回归 Transformer、潜在动力学模型
- **代表**：Dreamer 系列、Sora、Genie、DIAMOND
- **关键问题**：预测的准确性、长期一致性、物理合理性如何保证？

### 2.3 两大范式的关系

```
        Understanding ──────────> Predicting
        (感知现在)                (推演未来)
              \                    /
               \                  /
                   Decision-Making
                   (决策与规划)
                        │
                        ▼
                   Intelligent Agent
                   (智能体)
```

理解世界是预测世界的前提，预测世界是决策与规划的基础。一个真正强大的世界模型需要同时具备这两种能力。

---

## 3. 历史脉络与里程碑

| 年份 | 事件 | 意义 |
|:---|:---|:---|
| **1991** | Richard Sutton 提出 **Dyna 架构** | 首次将"学习世界模型+用模型规划"形式化为统一框架 |
| **2013** | PILCO（Deisenroth & Rasmussen） | 高斯过程世界模型，实现数据高效的模型基强化学习 |
| **2018** | Ha & Schmidhuber 发表 **"World Models"** | 用 VAE + RNN 在 Dream 环境中训练 agent，引爆概念 |
| **2018** | 谷歌提出 **SV2P**（Stochastic Variational Video Prediction） | 随机视频预测的开创性工作 |
| **2019–2023** | **Dreamer 系列**（Dreamer V1 → V3） | RSSM（Recurrent State-Space Model）成为世界模型标准框架之一 |
| **2022** | Yann LeCun 发表 **"A Path Towards Autonomous Machine Intelligence"** | 提出 JEPA 架构蓝图，主张放弃像素重建式世界模型 |
| **2023** | Meta 发布 **I-JEPA** | JEPA 的首个工程落地，在 ImageNet 任务上超越像素重建方法 |
| **2024.02** | OpenAI 发布 **Sora** | "Video generation models as world simulators"，视频生成即世界模拟 |
| **2024.02** | Google DeepMind 发布 **Genie** | 从无标注互联网视频中学习可交互的生成式环境 |
| **2024.06** | Meta 发布 **V-JEPA** | JEPA 扩展到视频理解，学习视频的抽象表征 |
| **2024.12** | DeepMind 发布 **Genie 2** | 11B 参数的大规模基础世界模型 |
| **2025.01** | NVIDIA 发布 **Cosmos** | 面向物理 AI 的世界基础模型平台 |
| **2025.06** | Meta 发布 **V-JEPA 2** | 百万小时视频预训练，纯视觉自监督达到顶尖表现 |

---

## 4. 主要技术路线

### 4.1 生成式路线：像素级世界模拟

核心思想是直接生成未来的视觉观测（图像/视频帧）。

- **自回归视频预测**：SV2P → VideoGPT → iVideoGPT
- **扩散模型**：DIAMOND → Sora → Cosmos → WorldDreamer
- **关键优势**：预测结果可直观可视化，生成质量不断增强
- **关键缺陷**：像素级重建浪费大量计算资源于无关细节（如墙壁纹理），且长期预测容易模糊失真

### 4.2 隐空间路线：抽象动力学学习

核心思想是在紧凑的隐空间中学习环境动力学，而非直接生成像素。

- **RSSM（Recurrent State-Space Model）**：PlaNet → Dreamer V1/V2/V3/TD-MPC2
- **Transformer 动力学**：IRIS、TWM
- **关键优势**：计算高效，适合长期规划，天然适应强化学习
- **关键缺陷**：隐空间可解释性差，不利于人类理解与评估

### 4.3 JEPA 路线：表征空间预测

Yann LeCun 提出的第三条路线，核心洞察是"不要试图预测像素——在抽象表征空间中做预测"。

- **I-JEPA（Image JEPA）**：2023，图像级别，预测同一张图中被遮挡区域在表征空间的嵌入
- **V-JEPA（Video JEPA）**：2024，视频级别，预测被遮挡时空块的嵌入
- **V-JEPA 2**：2025，百万小时视频预训练，在多个视频理解基准上达到 SOTA
- **MC-JEPA**：多摄像头 3D 场景理解
- **核心思想**：给定 context block 的嵌入，预测 target block 的嵌入。不需要像素解码器，避免了"生成幻觉"。

```
JEPA 架构示意：
   Context blocks (已知区域) ──> Context Encoder ──> s_x ──┐
                                                            ├──> 预测 loss（表征空间）
   Target blocks (待预测区域) ──> Target Encoder ──> s_y ──┘
                                                                （无解码器！）
```

### 4.4 大规模基础世界模型路线

2024–2025 年出现的新范式：直接用海量互联网数据训练一个可被多种下游任务调用的**通用世界模型**。

- **Sora / Genie / Cosmos**：视频生成为核心能力
- **GR00T N1**：NVIDIA 发布的通用人形机器人基础世界模型
- **UniSim**：统一传感器仿真器，可模拟多种模态的传感器数据
- **关键特点**：Scale is all you need，可以 zero-shot 泛化到没见过的新环境

### 4.5 四条路线对比

| 维度 | 生成式（像素级） | 隐空间动力学 | JEPA | 基础世界模型 |
|:---|:---|:---|:---|:---|
| 输出形式 | 图像/视频帧 | 隐状态向量 | 表征嵌入 | 多样化（视频/动作/状态） |
| 计算效率 | 低（生成像素） | 高 | 高（无解码器） | 极高（需大规模） |
| 长期预测 | 差（漂移模糊） | 好 | 待验证 | 中等 |
| 可解释性 | 高（可视） | 低 | 中等 | 中等 |
| 代表方法 | Sora, DIAMOND | DreamerV3 | I/V-JEPA | Genie 2, Cosmos |

---

## 5. 代表论文清单（含 Full Title）

### 第一类：奠基性经典（Foundations）

1. **"Dyna, an Integrated Architecture for Learning, Planning, and Reacting"**
   — Richard S. Sutton, 1991, *ACM SIGART Bulletin*

2. **"PILCO: A Model-Based and Data-Efficient Approach to Policy Search"**
   — Marc Peter Deisenroth & Carl Edward Rasmussen, 2011, *ICML*

3. **"World Models"**
   — David Ha & Jürgen Schmidhuber, 2018, *arXiv / NeurIPS 2018*

4. **"Stochastic Variational Video Prediction"**
   — Mohammad Babaeizadeh, Chelsea Finn, Dumitru Erhan, Roy H. Campbell, Sergey Levine, 2018, *ICLR*

5. **"Learning Latent Dynamics for Planning from Pixels"**
   — Danijar Hafner, Timothy Lillicrap, Ian Fischer, Ruben Villegas, David Ha, Honglak Lee, James Davidson, 2019, *ICML*

6. **"Dream to Control: Learning Behaviors by Latent Imagination"**
   — Danijar Hafner, Timothy Lillicrap, Jimmy Ba, Mohammad Norouzi, 2020, *ICLR*

7. **"Mastering Atari with Discrete World Models"**
   — Danijar Hafner, Timothy Lillicrap, Mohammad Norouzi, Jimmy Ba, 2021, *ICLR*

8. **"A Path Towards Autonomous Machine Intelligence"**
   — Yann LeCun, 2022, *OpenReview / arXiv*

9. **"Mastering Diverse Domains through World Models"**
   — Danijar Hafner, Jurgis Pasukonis, Jimmy Ba, Timothy Lillicrap, 2023, *arXiv*

### 第二类：视频预测与生成（Video Prediction & Generation）

10. **"VideoGPT: Video Generation using VQ-VAE and Transformers"**
    — Wilson Yan, Yunzhi Zhang, Pieter Abbeel, Aravind Srinivas, 2021, *arXiv*

11. **"Make-A-Video: Text-to-Video Generation without Text-Video Data"**
    — Uriel Singer et al. (Meta AI), 2022, *arXiv*

12. **"Video Generation Models as World Simulators"**
    — OpenAI (Tim Brooks, Bill Peebles et al.), 2024, *OpenAI Technical Report*（即 Sora 技术报告）

13. **"Learning Interactive Real-World Simulators"**
    — Sherry Yang, Yilun Du et al. (Google DeepMind / UC Berkeley), 2024, *ICLR*（即 UniSim）

14. **"Genie: Generative Interactive Environments"**
    — Jake Bruce, Michael Dennis et al. (Google DeepMind), 2024, *ICML*

15. **"Diffusion Models Are Real-Time Game Engines"**
    — Dani Valevski, Yaniv Leviathan, Moab Arar, Shlomi Fruchter, 2024, *arXiv*（即 GameNGen）

16. **"Diffusion for World Modeling: Visual Details Matter in Atari"**
    — Eloi Alonso, Adam Jelley, Vincent Micheli, Anssi Kanervisto, Thomas Lampe, Tim Pearce, 2024, *NeurIPS*（即 DIAMOND）

17. **"WorldDreamer: Towards General World Models for Video Generation via Predicting Masked Tokens"**
    — Xiaofeng Wang et al., 2024, *arXiv*

18. **"Pandora: Towards General World Model with Natural Language Actions and Video States"**
    — Jiannan Xiang et al., 2024, *arXiv*

19. **"iVideoGPT: Interactive VideoGPTs are Scalable World Models"**
    — Jialong Wu et al., 2024, *NeurIPS*

### 第三类：自动驾驶（Autonomous Driving）

20. **"GAIA-1: A Generative World Model for Autonomous Driving"**
    — Anthony Hu et al. (Wayve), 2023, *arXiv*

21. **"DriveDreamer: Towards Real-world-driven World Models for Autonomous Driving"**
    — Xiaofeng Wang et al., 2024, *arXiv*

22. **"OccWorld: Learning a 3D Occupancy World Model for Autonomous Driving"**
    — Wenzhao Zheng et al., 2023, *NeurIPS*

23. **"UniWorld: Autonomous Driving Pre-training via World Models"**
    — Chen Min et al., 2024, *ECCV*

24. **"WoVoGen: World Volume-aware Diffusion for Controllable Multi-camera Driving Scene Generation"**
    — Jiachen Lu et al., 2024, *ECCV*

25. **"DriveVLM: The Convergence of Autonomous Driving and Large Vision-Language Models"**
    — Xiaoyu Tian et al., 2024, *arXiv*

26. **"Vista: A Generalizable Driving World Model with High Fidelity and Versatile Controllability"**
    — Shenghao Qin et al., 2024, *NeurIPS*

27. **"GenAD: Generalized Predictive Model for Autonomous Driving"**
    — Wenzhao Zheng et al., 2024, *CVPR*

28. **"DrivingDiffusion: Layout-Guided Multi-view Driving Scene Video Generation with Latent Diffusion Model"**
    — Xiaoli Li et al., 2024, *ECCV*

29. **"ADriver-I: A General World Model for Autonomous Driving"**
    — Fan Jia et al., 2024, *arXiv*

### 第四类：具身智能与机器人（Embodied AI & Robotics）

30. **"UniSim: A Neural Closed-Loop Sensor Simulator"**
    — Ze Yang et al., 2023, *CVPR Highlight*

31. **"RT-2: Vision-Language-Action Models Transfer Web Knowledge to Robotic Control"**
    — Anthony Brohan et al. (Google DeepMind), 2023, *arXiv*

32. **"Learning Universal Policies via Text-Guided Video Generation"**
    — Yilun Du et al., 2024, *NeurIPS*（即 UniPi）

33. **"Zero-Shot Robotic Manipulation with Pretrained Image-Editing Diffusion Models"**
    — Kevin Black et al., 2024, *ICLR*（即 SuSIE）

34. **"Unleashing Large-Scale Video Generative Pre-training for Visual Robot Manipulation"**
    — Hongtao Wu et al., 2024, *ICLR*（即 GR-1）

35. **"IRASim: A Fine-Grained World Model for Robot Manipulation"**
    — Fangchen Liu et al., 2024, *arXiv*

36. **"RoboDreamer: Learning Compositional World Models for Robot Imagination"**
    — Siyue Zhou et al., 2024, *arXiv*

37. **"Navigation World Models"**
    — Amir Bar et al., 2024, *arXiv*

38. **"GR00T N1: An Open Foundation Model for Generalist Humanoid Robots"**
    — NVIDIA, 2025, *arXiv*

### 第五类：JEPA 系列（LeCun 的非生成世界模型路线）

39. **"A Path Towards Autonomous Machine Intelligence"**
    — Yann LeCun, 2022, *OpenReview*（同 #8，JEPA 蓝图）

40. **"Self-Supervised Learning from Images with a Joint-Embedding Predictive Architecture"**
    — Mahmoud Assran, Quentin Duval, Ishan Misra, Piotr Bojanowski, Pascal Vincent, Michael Rabbat, Yann LeCun, Nicolas Ballas, 2023, *CVPR*（即 **I-JEPA**）

41. **"Revisiting Feature Prediction for Learning Visual Representations from Video"**
    — Adrien Bardes, Quentin Garrido, Jean Ponce, Xinlei Chen, Michael Rabbat, Yann LeCun, Mahmoud Assran, Nicolas Ballas, 2024, *arXiv*（即 **V-JEPA**）

42. **"MC-JEPA: A Joint-Embedding Predictive Architecture for Self-Supervised Learning of Motion and Content Features"**
    — Adrien Bardes et al., 2024, *ICLR*

43. **"V-JEPA 2: Latent Video Prediction for Training Generalist Visuomotor Policies"**
    — Meta FAIR, 2025, *arXiv*（V-JEPA 的第二代，百万小时预训练）

### 第六类：2024–2025 最新进展（Rising Stars）

44. **"TD-MPC2: Scalable, Robust World Models for Continuous Control"**
    — Nicklas Hansen, Hao Su, Xiaolong Wang, 2024, *ICLR*

45. **"Reasoning with Language Model is Planning with World Model"**
    — Shibo Hao et al., 2023, *EMNLP*（即 RAP）

46. **"Is Your LLM Secretly a World Model of the Internet?"**
    — William Yue et al., 2024, *arXiv*（即 WebDreamer）

47. **"Open-Sora: Democratizing Efficient Video Production for All"**
    — Zangwei Zheng et al., 2024, *GitHub / arXiv*

48. **"Open-Sora Plan: Open-Source Large Video Generation Model"**
    — PKU-YuanLab et al., 2024, *GitHub / arXiv*

49. **"Audio-Visual World Models: Towards Multisensory Imagination in Sight and Sound"**
    — Changan Chen et al., 2024, *arXiv*

50. **"WorldModelBench: Judging Video Generation Models As World Models"**
    — Wenhao Ding et al., 2024, *arXiv*

51. **"Cosmos World Foundation Model Platform for Physical AI"**
    — NVIDIA (Ming-Yu Liu et al.), 2025, *arXiv*

52. **"PhysBench: Benchmarking and Enhancing Vision-Language Models for Physical World Understanding"**
    — Wei-Chiu Ma et al., 2024, *arXiv*

### 第六类补充：重要综述与基准

53. **"Understanding World or Predicting Future? A Comprehensive Survey of World Models"**
    — Zeyu Zhu et al. (Tsinghua University), 2024, *ACM Computing Surveys*

54. **"Is Sora a World Simulator? A Comprehensive Survey on General World Models and Beyond"**
    — Zheng Zhu et al., 2024, *arXiv*

55. **"World Models for Autonomous Driving: An Initial Survey"**
    — Yuhang Zhang et al., 2024, *IEEE TIV*

---

## 6. 应用领域

### 6.1 自动驾驶 🚗

世界模型在自动驾驶中扮演"虚拟司机教练"的角色——预测未来几秒的道路场景，评估不同驾驶动作的后果，生成 corner case 训练数据。

**代表性工作**：GAIA-1、DriveDreamer、OccWorld、GenAD

### 6.2 具身智能与机器人 🤖

机器人需要世界模型来想象"如果我伸手抓这个杯子，杯子会怎么动？桌子会不会翻？"——物理交互的后果模拟。

**代表性工作**：UniSim、RT-2、GR00T N1、IRASim

### 6.3 强化学习与游戏 🎮

Dreamer 系列证明了学一个世界模型比直接学策略更高效——在 Atari、Minecraft、DMC 等环境取得当时最优结果，且数据效率远超 model-free 方法。

**代表性工作**：Dreamer V1→V3、TD-MPC2、DIAMOND

### 6.4 视频生成 📹

Sora（2024）开启了一个新视角：**高质量的视频生成器本质上就是一个世界模拟器**——它能够隐式地理解物理规律（重力、碰撞、光影），才能生成物理上一致的视频。

**代表性工作**：Sora、VideoGPT、Genie、WorldDreamer

### 6.5 大语言模型的内在世界模型 🌐

LLM 在训练过程中是否也学到了一个"世界的内部模型"？研究表明，LLM 确实编码了空间坐标、棋盘状态、时间线等结构化知识。

**代表性工作**：RAP、WebDreamer、"Is Your LLM Secretly a World Model of the Internet?"

### 6.6 科学发现与物理仿真 🔬

在材料科学、药物发现、气候模拟等领域，世界模型可替代昂贵的物理仿真器，进行快速的 what-if 分析。

**代表性工作**：Cosmos（NVIDIA，面向物理 AI）、PhysBench

---

## 7. 关键挑战与未来方向

### 7.1 长期一致性与物理合理性

**挑战**：当前世界模型在短期预测（秒级）上表现不错，但长期预测（分钟级）很快漂移、模糊或出现物理上不合理的结果（物体凭空消失/出现、违反重力等）。

**可能方向**：
- 引入显式的物理约束（PDE / 刚体动力学）
- 多尺度层级化世界模型（粗粒度长期计划 + 细粒度短期执行）

### 7.2 评估标准的缺失

**挑战**：什么是"一个好的世界模型"？当前缺乏公认的评估 benchmark。不同领域评估方式差异巨大（游戏用 reward，视频用 FVD，驾驶用 nuScenes 指标）。

**可能方向**：WorldModelBench、PhysBench 等统一评估体系

### 7.3 计算成本

**挑战**：训练一个 Sora 级别或 Genie 2 级别的基础世界模型需要千万到上亿美元的 GPU 算力。学术界难以参与。

**可能方向**：
- 高效的训练架构（如 JEPA，无需像素解码器）
- 模型蒸馏、LoRA 微调等降低门槛的方法
- 开源社区的努力（Open-Sora、Open-Sora Plan）

### 7.4 像素预测 vs 表征预测的路线之争

**核心分歧**：
- **生成派**：像素级视频生成 = 世界模拟（Sora / Genie 路线）
- **抽象派**：像素预测浪费算力，应在表征空间做推理（LeCun / JEPA 路线）

目前尚无定论，两种路线各有优势。可能最终会融合——表征学习 + 条件像素生成。

### 7.5 泛化与现实差距（Sim-to-Real Gap）

**挑战**：在模拟环境中训练的世界模型，迁移到真实世界时表现断崖式下降。真实世界的非结构化噪声、光照变化、物理交互复杂度和无限细节都难以被完全建模。

### 7.6 因果推理能力

**挑战**：当前世界模型大多是"相关性的时间序列预测"，缺乏真正的因果推理能力——理解"如果 A 不发生，B 会怎样"这样的反事实。

---

## 8. 推荐入门路径

### 🐱 Kenzie 的三周阅读计划

#### Week 1：建立概念框架

| 顺序 | 论文 | 阅读重点 |
|:---|:---|:---|
| 1 | **World Models (Ha & Schmidhuber, 2018)** | 经典概念入门，VAE+MDN-RNN |
| 2 | **A Path Towards Autonomous Machine Intelligence (LeCun, 2022)** | JEPA 蓝图与高层哲学 |
| 3 | **Understanding World or Predicting Future? (Zhu et al., 2024)** | 体系化综述，建立全局地图 |

#### Week 2：深入技术路线

| 顺序 | 论文 | 阅读重点 |
|:---|:---|:---|
| 4 | **DreamerV3 (Hafner et al., 2023)** | RSSM + actor-critic in latent space |
| 5 | **I-JEPA (Assran et al., 2023)** | JEPA 首个落地实现 |
| 6 | **Video Generation Models as World Simulators (Sora, 2024)** | 视频生成=世界模拟的思路 |

#### Week 3：前沿与交叉

| 顺序 | 论文 | 阅读重点 |
|:---|:---|:---|
| 7 | **Genie (Bruce et al., 2024)** | 可交互世界模型 |
| 8 | **DIAMOND (Alonso et al., 2024)** | 扩散模型用于世界模型的细节讨论 |
| 9 | **自选一篇应用论文** | 根据自己的研究兴趣选一篇（驾驶/机器人/...） |

---

## 参考文献

> 完整论文列表见第 5 节。以下为推荐综述与入门资源：

- Zhu et al., *"Understanding World or Predicting Future? A Comprehensive Survey of World Models"*, ACM Computing Surveys, 2024
- Zhu et al., *"Is Sora a World Simulator? A Comprehensive Survey on General World Models and Beyond"*, arXiv, 2024
- GitHub: [Ody-trek/world-model-survey](https://github.com/Ody-trek/world-model-survey) — 47 篇论文系统整理（1991–2025）
- 中文知乎专栏：*"理解世界还是预测未来？清华大学世界模型全面综述"*, 2025

---

> 📝 **写作日期**：2026-07-19
> 📝 **最后更新**：2026-07-19
> 📝 **作者备注**：本导论为 VIVOSkinExpe/deepskin 项目背景下撰写，侧重于世界模型的基础概念和代表性工作综述。如有更新需求，可直接编辑此文件。
