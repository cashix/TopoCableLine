import os
import traceback
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from config import Config
from model import run, TOPO_NAMES, Grid, astar
import itertools

os.makedirs("output", exist_ok=True)

# Диагностика связности
cfg = Config()
grid = Grid(cfg.W, cfg.H, cfg.obstacles)
points = [tuple(cfg.source)] + [tuple(t[:2]) for t in cfg.tps]
n = len(points)

print("Проверка связности точек:")
for i, j in itertools.combinations(range(n), 2):
    p = astar(grid, points[i], points[j])
    status = f"OK ({len(p)-1} клеток)" if p else "НЕТ ПУТИ"
    print(f"  {points[i]} <-> {points[j]}: {status}")

print("\n" + "="*75)
print(f"{'принцип':16s}{'капзатры, тыс.руб':>18s}{'длина, км':>11s}{'ENS, кВт*ч/год':>16s}{'max dU, %':>10s}")
print("-" * 75)

res = {}
for topo in ("radial", "double", "trunk", "mst", "ring"):
    try:
        r = run(Config(topology=topo))
        res[topo] = r
        if r:
            print(f"{TOPO_NAMES[topo]:16s}{r['capex']:18.0f}{r['length']:11.1f}{r['ens']:16.1f}{r['max_du']:10.2f}")
        else:
            print(f"{TOPO_NAMES[topo]:16s}--- не найдено решение ---")
    except Exception as e:
        print(f"{TOPO_NAMES[topo]:16s}ОШИБКА: {e}")
        traceback.print_exc()

if res.get("mst") is not None:
    r = res["mst"]
    fig, ax = plt.subplots(figsize=(7, 7))
    for (rr, cc) in cfg.obstacles:
        ax.add_patch(plt.Rectangle((cc, rr), 1, 1, color="black"))
    for idx, e in enumerate(r["edges"]):
        ax.plot([c + 0.5 for (_, c) in e["path"]],
                [q + 0.5 for (q, _) in e["path"]], "-o", ms=2, lw=2)
        mid = e["path"][len(e["path"]) // 2]
        ax.annotate(str(r["secs"][idx]), (mid[1] + 0.6, mid[0] + 0.4),
                    fontsize=7, color="red")
    for i, (rr, cc) in enumerate(r["points"]):
        ax.plot(cc + 0.5, rr + 0.5, "s", ms=12,
                color="yellow" if i == 0 else "red")
    ax.set_xlim(0, cfg.W); ax.set_ylim(cfg.H, 0)
    ax.set_xticks(range(cfg.W + 1)); ax.set_yticks(range(cfg.H + 1))
    ax.grid(alpha=.3)
    ax.set_title("Базовый сценарий: дерево (MST), сечения мм²")
    fig.savefig("output/map.png", dpi=150)
    print("\nкарта сохранена: output/map.png")