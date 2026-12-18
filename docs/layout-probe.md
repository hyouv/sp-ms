# Abyss 单席站位对照实验

这项实验测量固定出战阵容下，改变一名玩家的站位与朝向能获得多少改善。使用 N25–N30 蒸馏 M0，按 42cac7f 的多人 u0 配置加载 team 模型，贪心决策、BF16、原版 Match 和 pegasus-addition-v1。无需训练。常规 worker 仅在显式设置 ARK_PROBE_TRACES 时启用录制。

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

从工作区直接启动实验。将采集数据、指标、报告和需要保留的权重写入 `runs/<实验名>/`。

已有录制数据时可直接在 CPU 上重放。数据目录需要包含配套的 `plan.json` 和 `traces/<seed>.json.gz`。示例抽取一组普通战和一组矩兽战。

```sh
python -m sp_ms.probe_run --data runs/example/data --output runs/example/results --workers 2 --normal 1 --beast 1
```

报告写到 `results/report.md` 和 `results/summary.json`。逐项最优值使用事后结算，只用于衡量这批候选的改善空间。验证模型收益还需要在未见房间中仅凭战前信息选方案。

## 输出

每次实验使用单独的 OUT 目录。进入该目录后可用以下命令检查状态。

```sh
cat results/report.md
tail -n 8 collect.log replay.log
```

results/summary.json 的 status 为 complete 表示两类样本均已达标。running 是中间结果，早结束的房间可能占比较高。insufficient_rooms 表示计划用尽。若进程异常退出仍会留下最后一次快照，需同时核对日志。

## 测量口径

- 普通战预排 320 个自然房间，每局预先指定 R8–13 中的一回合，依次轮转，取 256 个通过校验的房间。未进入指定回合的房间单列。矩兽从另一段种子中按开局公开的 boss_17 筛 208 个房间，取 128 个进入 R14 且通过校验的房间。两套种子互斥，矩兽指标条件为已入场。
- 每局用独立随机流在可用的非空布局决策中抽一席。对实际 M0 方案做两次移动、两次转向、两次换位、一次混合扰动的候选尝试，原版合法掩码、validatePlan 和 executeLayout 均需通过。备选不足时尝试其他可执行改动。始终保留出战干员 UID、装备和召唤物目标，按最终位置和方向去重。固定其他三席的**已录制动作**，不重新调用队友策略。只测同一回合，不估计后续运营收益。
- 录制 reset、逐步指令、所选引擎动作摘要或布局指纹、执行状态及 R8–14 结算审计摘要。每条分支从开局重放原始 Match，核验原动作、座位、回合和布局前指纹。基线的目标回合及所有分支的 R8 起早期回合审计摘要必须与录制时一致。受阻或出现分歧的候选不参与比较。不同动作可能消耗不同随机数。
- 个人完美防守按目标席在联防前的计数漏怪是否为零。团队扣血按联防结算的各席 billedLpLost 增量求和，逐席以战前 LP 封顶。矩兽按 R14 原始共享血池与引擎判定，排除 R15。随机替代列计算七个有效替代的等权均值，逐房平均。
- 单指标事后最优分别取八个方案中最好的结算，包含原动作。它用到了实际结果，不能当作可部署的收益。summary.json 的 joint_oracle 列按同一方案计算，普通战优先减少团队扣血，再看个人完美率、漏怪和个人扣血。矩兽优先击杀，再看血池削减和剩余 LP。by_round 与 beast_by_survivors 提供分层统计。

## 新实验与续跑

以下命令适用于 Linux。先安装与 GPU 匹配的 CUDA 版 PyTorch，再运行 `python -m pip install -r requirements-collect.txt`。从仓库根目录执行，确保 Node.js 24 在 PATH 中。权重不随仓库提供。只加载受信任的模型文件，采集器在反序列化前校验 M0 的 SHA-256。

```text
e7c823803e63123a9daa4a8328a8d5fa7f307f03e45c5130a7b829d8ab7a1cf7
```

示例并行度用于多核服务器。小规模验证可降低 workers 并分别向采集器和重放器传入 `--normal` 与 `--beast`。采集器参数表示开局数，重放器参数表示所需有效组数。若遇到团灭，两者设成相同数量可能无法达标。

```sh
OUT=runs/probe-m0
CKPT=weights/distill_solo_v4_abcd_n25_n30_20261216/best.pt
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir -p "$OUT"
CUDA_VISIBLE_DEVICES=0 nohup python -u -m sp_ms.probe_collect \
  --output "$OUT/data" --checkpoint "$CKPT" --workers 40 \
  > "$OUT/collect.log" 2>&1 </dev/null &
echo $! > "$OUT/collect.pid"
```

等 data/plan.json 生成并出现 trace 后启动第二条命令。若采集已经结束可省略 --collector-pid。

```sh
nohup nice -n 5 python -u -m sp_ms.probe_run \
  --data "$OUT/data" --output "$OUT/results" --workers 28 \
  --collector-pid "$OUT/collect.pid" > "$OUT/replay.log" 2>&1 </dev/null &
echo $! > "$OUT/replay.pid"
```

同一目录同时只运行一个采集器和一个重放器。data/stop.request 和 results/stop.request 可分别让两者在批次间退出。停止后以原目录、相同版本和参数再执行可复用完整记录。更换录制、候选生成或指标逻辑时使用新目录。data/skipped.jsonl 记录采集失败，results/errors.jsonl 记录重放异常，results/rooms/ 保存逐房结果、候选方案与排除原因。单房重放命令如下。

```sh
node src/probe_replay.mjs "$OUT/data/traces" 1100000000 8
node --test tests/*.test.mjs
python -m unittest discover -s tests -p test_probe_report.py
```
