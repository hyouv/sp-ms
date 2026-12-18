# SP-MS

针对《明日方舟》卫戍协议的多人强化学习研究项目。首个实验固定干员、装备和队友动作，测量只改一席的站位与朝向能少扣多少团队 LP，能多打赢多少场矩兽战。

本仓库提供机制数据盘点工具、冻结策略采集器、原版 Match 分支重放、候选站位生成和配对统计。战斗评估网络与后续训练仍在设计阶段。

## 快速开始

需要 Python 3.10+ 和 Node.js 24。下列检查无需 GPU、模型权重或第三方 Python 包。

```sh
git clone --recurse-submodules https://github.com/hyouv/sp-ms.git
cd sp-ms
python -m sp_ms.catalog
python -m unittest discover -s tests
node --test tests/probe.test.mjs
node src/probe_seeds.mjs 1100000320 3
```

如果已经克隆主仓库，先执行 `git submodule update --init --recursive`。最后一条命令通过开局公开信息筛选自然抽中矩兽的种子，预期输出 `[1100000322,1100000323,1100000324]`。

## 研究路线

| 阶段 | 要解决的问题 | 当前进度 |
|---|---|---|
| 0 · 机制与数据 | 观测和结算能否准确复现？ | 已有字段盘点、动作录制、重放和审计 |
| 1 · 战斗评估 | 能否在交战前选出更好的方案？ | 已有候选对照实验，待训练评估网络 |
| 2 · 条件策略 | 能否执行多种阵容并适时转型？ | 计划中 |
| 3 · 多人协作 | 能否根据公开信息分配资源和联防？ | 计划中 |
| 4 · 策略迭代 | 如何保留强项并改善弱项？ | 计划中 |

- [五阶段路线与验收标准](docs/roadmap.md)
- [Phase 0–1 机制知识库、采样和训练设计](docs/phase-0-1.md)
- [站位实验复现、报告与指标定义](docs/layout-probe.md)

## 运行实验

已有录制数据时可直接在 CPU 上重放。数据目录需要包含配套的 `plan.json` 和 `traces/<seed>.json.gz`。示例抽取一组普通战和一组矩兽战。

```sh
python -m sp_ms.probe_run --data runs/example/data --output runs/example/results --workers 2 --normal 1 --beast 1
```

报告写到 `results/report.md` 和 `results/summary.json`。逐项最优值使用事后结算，只用于衡量这批候选的改善空间。验证模型收益还需要在未见房间中仅凭战前信息选方案。

自行采集需要 CUDA、匹配的 PyTorch、[采集依赖](requirements-collect.txt) 和指定的 M0 权重。权重和原始对局不随仓库发布。采集器会校验源文件与检查点，具体要求见[实验说明](docs/layout-probe.md)。

## 依赖与许可

底层模拟器、合法动作执行器与 M0 推理代码来自 [hyouv/sp-coop](https://github.com/hyouv/sp-coop/tree/42cac7f5752fa7e97d77bc77764d56319dcd2c36)，通过 Git 子模块锁定。主仓库代码采用 [GPL-3.0-or-later](LICENSE)。本项目为非官方研究项目，游戏数据、角色、名称及第三方内容的权利归各自权利人，详见 [NOTICE](NOTICE)。
