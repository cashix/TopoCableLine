"""Исследовательская часть: 10 графиков для работы."""
import os
import csv
import random
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.gridspec import GridSpec
import numpy as np
from config import Config
from model import run, TOPO_NAMES, Grid, astar

# Русский шрифт для matplotlib
plt.rcParams['font.family'] = 'DejaVu Sans'
plt.rcParams['axes.unicode_minus'] = False

os.makedirs("output", exist_ok=True)
os.makedirs("output/schemes", exist_ok=True)

TOPS = ("radial", "double", "trunk", "mst", "ring")
TOP_COLORS = {
    "radial": "#E74C3C",   # красный
    "double": "#3498DB",   # синий
    "trunk": "#F39C12",    # оранжевый
    "mst": "#27AE60",      # зелёный
    "ring": "#9B59B6"      # фиолетовый
}

def random_cfg(seed, n_tp, p_obs):
    rnd = random.Random(seed)
    cells = [(r, c) for r in range(20) for c in range(20)]
    rnd.shuffle(cells)
    k = int(p_obs * 400)
    source = cells[k]
    tps = [(r, c, rnd.choice([250, 400, 630])) for r, c in cells[k+1:k+1+n_tp]]
    return Config(obstacles=cells[:k], source=source, tps=tps)

# ============================================================
# ГРАФИК 1: Схемы всех 5 топологий (принципы работы)
# ============================================================
def plot_topology_schemes():
    fig, axes = plt.subplots(1, 5, figsize=(18, 4))
    descriptions = {
        "radial": "Радиальная:\nкаждая ТП\nотдельной линией",
        "double": "Двухлучевая:\nрезервирование\nкаждой ТП",
        "trunk": "Магистральная:\nнакопление\nнагрузки",
        "mst": "Дерево (MST):\nмин. длина\nсети",
        "ring": "Кольцевая:\nдвухстороннее\nпитание"
    }
    
    for ax, topo in zip(axes, TOPS):
        cfg = Config(topology=topo)
        r = run(cfg)
        if r:
            for (rr, cc) in cfg.obstacles:
                ax.add_patch(plt.Rectangle((cc, rr), 1, 1, color="black", alpha=0.3))
            
            color = TOP_COLORS[topo]
            for idx, e in enumerate(r["edges"]):
                x = [c + 0.5 for (_, c) in e["path"]]
                y = [q + 0.5 for (q, _) in e["path"]]
                ax.plot(x, y, "-o", color=color, lw=2.5, ms=4, alpha=0.85)
            
            for i, (rr, cc) in enumerate(r["points"]):
                color_pt = "gold" if i == 0 else "red"
                ax.plot(cc + 0.5, rr + 0.5, "s", ms=14, color=color_pt,
                       markeredgecolor="black", markeredgewidth=1.5)
                label = "ИП" if i == 0 else f"ТП{i}"
                ax.annotate(label, (cc + 0.5, rr + 0.5), fontsize=8,
                           ha="center", va="bottom", xytext=(0, 6),
                           textcoords="offset points", fontweight="bold")
            
            ax.set_xlim(0, cfg.W); ax.set_ylim(cfg.H, 0)
            ax.set_xticks([]); ax.set_yticks([])
            ax.set_title(descriptions[topo], fontsize=11, fontweight="bold",
                        color=color, pad=10)
            ax.grid(alpha=0.2)
    
    fig.suptitle("Принципы построения топологий сетей 10 кВ",
                 fontsize=14, fontweight="bold", y=1.05)
    plt.tight_layout()
    fig.savefig("output/schemes/fig01_topology_principles.png", dpi=200, bbox_inches='tight')
    plt.close()
    print("✓ Рис. 1: Принципы топологий")

# ============================================================
# ГРАФИК 2: Сравнение топологий по 4 ключевым метрикам
# ============================================================
def plot_metrics_comparison():
    import matplotlib.pyplot as plt
    import numpy as np
    
    # Создаём папку для графиков
    import os
    os.makedirs("output", exist_ok=True)
    
    # Конфигурации для разных топологий
    topologies = [
        ("radial", "Радиальная"),
        ("double", "Двухлучевая"),
        ("trunk", "Магистральная"),
        ("mst", "Дерево (MST)"),
        ("ring", "Кольцевая")
    ]
    
    metrics = {
        "capex": [],
        "length": [],
        "ens": [],
        "max_du": []
    }
    
    # Расчёт для каждой топологии
    for topo_key, topo_name in topologies:
        config = Config(topology=topo_key)
        result = run(config)
        
        if result:
            metrics["capex"].append(result["capex"])
            metrics["length"].append(result["length"])
            metrics["ens"].append(result["ens"])
            metrics["max_du"].append(result["max_du"])
        else:
            metrics["capex"].append(0)
            metrics["length"].append(0)
            metrics["ens"].append(0)
            metrics["max_du"].append(0)
    
    # Создаём фигуру с 4 подграфиками
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    # Метрики и их параметры (ВСЕ названия в нижнем регистре)
    metric_configs = [
        ("capex", "Капитальные затраты, тыс. руб.", "RdYlGn_r", axes[0, 0]),
        ("length", "Длина КЛ, км", "viridis", axes[0, 1]),
        ("ens", "Недоотпуск электроэнергии, кВт·ч", "Reds", axes[1, 0]),
        ("max_du", "Максимальное ΔU, %", "plasma", axes[1, 1])
    ]
    
    topo_names = [name for _, name in topologies]
    
    for metric_key, metric_title, cmap_name, ax in metric_configs:
        values = metrics[metric_key]
        
        # Получаем colormap (совместимо с любой версией matplotlib)
        try:
            import matplotlib
            cmap = matplotlib.colormaps[cmap_name]
        except (AttributeError, KeyError):
            cmap = plt.get_cmap(cmap_name)
        
        colors = cmap(np.linspace(0.3, 0.9, len(values)))
        
        bars = ax.bar(range(len(values)), values, color=colors, edgecolor='black', linewidth=0.5)
        
        # Подписи
        ax.set_xticks(range(len(topo_names)))
        ax.set_xticklabels(topo_names, rotation=45, ha='right', fontsize=10)
        ax.set_ylabel(metric_title, fontsize=12)
        ax.set_title(metric_title, fontsize=14, fontweight='bold')
        ax.grid(axis='y', alpha=0.3)
        
        # Добавляем значения над столбцами
        for bar, val in zip(bars, values):
            height = bar.get_height()
            if val > 0:
                ax.text(bar.get_x() + bar.get_width()/2., height,
                       f'{val:.1f}',
                       ha='center', va='bottom', fontsize=9)
    
    plt.tight_layout()
    plt.savefig("output/fig02_metrics_comparison.png", dpi=300, bbox_inches='tight')
    plt.close()
    
    print("✓ Рис. 2: Столбчатые диаграммы сравнения топологий сохранены")

# ============================================================
# ГРАФИК 3: Радарная диаграмма (многокритериальное сравнение)
# ============================================================
def plot_radar():
    results = {t: run(Config(topology=t)) for t in TOPS}
    
    metrics_names = ["Длина", "Капзатраты", "ENS", "Потери", "ΔU макс"]
    N = len(metrics_names)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    angles += angles[:1]
    
    fig, ax = plt.subplots(figsize=(9, 9), subplot_kw=dict(polar=True))
    
    # Нормализация к диапазону 0-1 (чем меньше, тем лучше)
    all_vals = {k: [results[t][k] for t in TOPS] for k in ["length", "capex", "ens"]}
    max_vals = {k: max(v) for k, v in all_vals.items()}
    
    # Расчёт потерь мощности для каждой топологии
    losses = {}
    for t in TOPS:
        r = results[t]
        total_loss = 0
        cfg = Config(topology=t)
        for k, e in enumerate(r["edges"]):
            length = (len(e["path"]) - 1) * cfg.cell_km
            sec = r["secs"][k]
            I = r["flows_normal"][k] / (np.sqrt(3) * cfg.U_nom) if r["flows_normal"][k] > 0 else 0
            from model import cab
            R = cab(sec)[3] * length
            total_loss += 3 * I**2 * R / 1000
        losses[t] = total_loss
    max_loss = max(losses.values())
    max_du = max([results[t]["max_du"] for t in TOPS])
    
    for topo in TOPS:
        r = results[topo]
        values = [
            r["length"] / max_vals["length"],
            r["capex"] / max_vals["capex"],
            r["ens"] / max_vals["ens"],
            losses[topo] / max_loss,
            r["max_du"] / max_du
        ]
        values += values[:1]
        
        ax.plot(angles, values, 'o-', linewidth=2.5,
               label=TOPO_NAMES[topo], color=TOP_COLORS[topo])
        ax.fill(angles, values, alpha=0.15, color=TOP_COLORS[topo])
    
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(metrics_names, fontsize=10, fontweight="bold")
    ax.set_ylim(0, 1.1)
    ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_yticklabels(["0.2", "0.4", "0.6", "0.8", "1.0"], fontsize=8)
    ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1), fontsize=10)
    ax.set_title("Многокритериальное сравнение топологий\n(чем меньше площадь — тем лучше)",
                 fontsize=13, fontweight="bold", pad=30)
    plt.tight_layout()
    fig.savefig("output/fig03_radar_comparison.png", dpi=200, bbox_inches='tight')
    plt.close()
    print("✓ Рис. 3: Радарная диаграмма")

# ============================================================
# ГРАФИК 4: Загрузка кабелей в нормальном и послеаварийном режимах
# ============================================================
def plot_cable_loading():
    fig, axes = plt.subplots(1, 5, figsize=(20, 4))
    
    for ax, topo in zip(axes, TOPS):
        r = run(Config(topology=topo))
        if not r:
            continue
        
        indices = list(range(len(r["cable_details"])))
        normal = [d["loading_normal_pct"] for d in r["cable_details"]]
        emergency = [d["loading_emergency_pct"] for d in r["cable_details"]]
        
        x = np.arange(len(indices))
        w = 0.35
        
        ax.bar(x - w/2, normal, w, label="Нормальный",
              color="#3498DB", edgecolor="black", linewidth=0.5)
        ax.bar(x + w/2, emergency, w, label="Послеаварийный",
              color="#E74C3C", edgecolor="black", linewidth=0.5)
        
        ax.axhline(y=100, color="red", linestyle="--", linewidth=1.5, alpha=0.7)
        ax.axhline(y=80, color="orange", linestyle=":", linewidth=1, alpha=0.7)
        
        ax.set_xlabel("Участок", fontsize=10)
        ax.set_ylabel("Загрузка, %", fontsize=10)
        ax.set_title(TOPO_NAMES[topo], fontsize=11, fontweight="bold",
                    color=TOP_COLORS[topo])
        ax.set_xticks(x)
        ax.set_xticklabels([f"У{i+1}" for i in indices], fontsize=8)
        ax.set_ylim(0, max(max(emergency), 100) * 1.2)
        ax.grid(axis="y", alpha=0.3)
        
        if topo == "ring":
            ax.legend(fontsize=8, loc="upper right")
    
    fig.suptitle("Загрузка кабелей по участкам: нормальный vs послеаварийный режим",
                 fontsize=14, fontweight="bold", y=1.05)
    plt.tight_layout()
    fig.savefig("output/fig04_cable_loading.png", dpi=200, bbox_inches='tight')
    plt.close()
    print("✓ Рис. 4: Загрузка кабелей")

# ============================================================
# ГРАФИК 5: Накопление мощности в магистрали vs радиальной
# ============================================================
def plot_flow_accumulation():
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    
    for ax, topo in zip(axes, ["radial", "trunk"]):
        r = run(Config(topology=topo))
        if not r:
            continue
        
        # Для каждого участка - накопленный поток мощности
        edges_sorted = []
        for k, e in enumerate(r["edges"]):
            length = (len(e["path"]) - 1) * 0.5
            flow = r["flows_normal"][k]
            edges_sorted.append((k, length, flow, f"Участок {e['u']}→{e['v']}"))
        
        edges_sorted.sort(key=lambda x: x[2], reverse=True)
        
        labels = [e[3] for e in edges_sorted]
        flows = [e[2] for e in edges_sorted]
        
        color = TOP_COLORS[topo]
        bars = ax.barh(labels, flows, color=color, edgecolor="black",
                      linewidth=0.5, alpha=0.85)
        
        # Подпись значений
        for bar, flow in zip(bars, flows):
            ax.text(bar.get_width() + 5, bar.get_y() + bar.get_height()/2,
                   f"{flow:.0f} кВА", va="center", fontsize=9, fontweight="bold")
        
        ax.set_xlabel("Поток мощности, кВА", fontsize=11)
        ax.set_ylabel("Участок", fontsize=11)
        ax.set_title(TOPO_NAMES[topo], fontsize=12, fontweight="bold", color=color)
        ax.grid(axis="x", alpha=0.3)
        ax.invert_yaxis()
    
    fig.suptitle("Распределение потоков мощности по участкам сети",
                 fontsize=14, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig("output/fig05_flow_accumulation.png", dpi=200, bbox_inches='tight')
    plt.close()
    print("✓ Рис. 5: Накопление потоков")

# ============================================================
# ГРАФИК 6: Масштабирование — зависимость от числа ТП
# ============================================================
def plot_scaling():
    ns = list(range(3, 11))
    metrics_data = {m: {t: [] for t in TOPS}
                   for m in ["capex", "length", "ens", "reliab"]}
    
    for n_tp in ns:
        for t in TOPS:
            caps, lens, enss, rels = [], [], [], []
            for seed in range(5):
                r = run(random_cfg(seed, n_tp, 0.15))
                if r:
                    caps.append(r["capex"])
                    lens.append(r["length"])
                    enss.append(r["ens"])
                    rels.append(r["reliab"])
            if caps:
                metrics_data["capex"][t].append(np.mean(caps))
                metrics_data["length"][t].append(np.mean(lens))
                metrics_data["ens"][t].append(np.mean(enss))
                metrics_data["reliab"][t].append(np.mean(rels))
            else:
                for m in metrics_data:
                    metrics_data[m][t].append(None)
    
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    titles = {
        "capex": ("Капитальные затраты", "тыс.руб"),
        "length": ("Длина сети", "км"),
        "ens": ("Недоотпуск энергии", "кВт·ч/год"),
        "reliab": ("Коэффициент надёжности", "ед.")
    }
    
    for ax, metric in zip(axes.flatten(), metrics_data.keys()):
        for t in TOPS:
            values = metrics_data[metric][t]
            valid_ns = [ns[i] for i in range(len(values)) if values[i] is not None]
            valid_vals = [v for v in values if v is not None]
            
            if metric == "reliab":
                valid_vals = [v * 100 for v in valid_vals]
            
            ax.plot(valid_ns, valid_vals, 'o-', ms=6, lw=2,
                   label=TOPO_NAMES[t], color=TOP_COLORS[t], alpha=0.85)
        
        ax.set_xlabel("Количество ТП", fontsize=11)
        ax.set_ylabel(f"{titles[metric][0]}, {titles[metric][1]}", fontsize=11)
        ax.set_title(f"{titles[metric][0]} vs число ТП", fontsize=11, fontweight="bold")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8, loc="best")
    
    fig.suptitle("Масштабирование сети: влияние числа ТП на ключевые показатели",
                 fontsize=14, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig("output/fig06_scaling_tps.png", dpi=200, bbox_inches='tight')
    plt.close()
    print("✓ Рис. 6: Масштабирование")

# ============================================================
# ГРАФИК 7: Чувствительность к плотности препятствий
# ============================================================
def plot_obstacle_sensitivity():
    densities = [0.0, 0.05, 0.10, 0.15, 0.20, 0.25]
    capex_data = {t: [] for t in TOPS}
    length_data = {t: [] for t in TOPS}
    
    for p in densities:
        for t in TOPS:
            caps, lens = [], []
            for seed in range(5):
                r = run(random_cfg(seed, 6, p))
                if r:
                    caps.append(r["capex"])
                    lens.append(r["length"])
            capex_data[t].append(np.mean(caps) if caps else None)
            length_data[t].append(np.mean(lens) if lens else None)
    
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    
    for t in TOPS:
        axes[0].plot([p*100 for p in densities], capex_data[t], 'o-', ms=6, lw=2,
                    label=TOPO_NAMES[t], color=TOP_COLORS[t])
        axes[1].plot([p*100 for p in densities], length_data[t], 'o-', ms=6, lw=2,
                    label=TOPO_NAMES[t], color=TOP_COLORS[t])
    
    for ax, ylabel, title in zip(axes,
                                  ["Капзатраты, тыс.руб", "Длина, км"],
                                  ["Влияние на стоимость", "Влияние на длину"]):
        ax.set_xlabel("Плотность препятствий, %", fontsize=11)
        ax.set_ylabel(ylabel, fontsize=11)
        ax.set_title(title, fontsize=12, fontweight="bold")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=9)
    
    fig.suptitle("Чувствительность показателей к плотности застройки (препятствиям)",
                 fontsize=14, fontweight="bold", y=1.03)
    plt.tight_layout()
    fig.savefig("output/fig07_obstacle_sensitivity.png", dpi=200, bbox_inches='tight')
    plt.close()
    print("✓ Рис. 7: Чувствительность к препятствиям")

# ============================================================
# ГРАФИК 8: Фронт Парето "Стоимость vs Надёжность"
# ============================================================
def plot_pareto():
    results = []
    for t in TOPS:
        for seed in range(10):
            r = run(random_cfg(seed, 6, 0.15))
            if r:
                results.append({
                    "topo": t,
                    "capex": r["capex"],
                    "reliab": r["reliab"] * 100,
                    "ens": r["ens"]
                })
    
    fig, ax = plt.subplots(figsize=(10, 7))
    
    for t in TOPS:
        data = [r for r in results if r["topo"] == t]
        if data:
            ax.scatter([d["capex"] for d in data],
                      [d["reliab"] for d in data],
                      s=80, alpha=0.7, label=TOPO_NAMES[t],
                      color=TOP_COLORS[t], edgecolor="black", linewidth=0.5)
    
    # Выделить "облако" и показать фронт
    ax.set_xlabel("Капитальные затраты, тыс.руб", fontsize=12)
    ax.set_ylabel("Коэффициент надёжности, %", fontsize=12)
    ax.set_title("Фронт Парето: компромисс «Стоимость — Надёжность»",
                fontsize=14, fontweight="bold", pad=15)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=10, loc="lower right")
    
    # Аннотация зон
    ax.axvline(x=100000, color="gray", linestyle="--", alpha=0.5)
    ax.axhline(y=99.95, color="gray", linestyle="--", alpha=0.5)
    ax.text(40000, 99.5, "Зона низкой\nстоимости", fontsize=9,
           color="gray", ha="center", style="italic")
    ax.text(180000, 99.99, "Зона высокой\nнадёжности", fontsize=9,
           color="gray", ha="center", style="italic")
    
    plt.tight_layout()
    fig.savefig("output/fig08_pareto_front.png", dpi=200, bbox_inches='tight')
    plt.close()
    print("✓ Рис. 8: Фронт Парето")

# ============================================================
# ГРАФИК 9: Полная стоимость за жизненный цикл (TCO)
# ============================================================
def plot_tco():
    years = 25
    energy_price = 5.0  # руб/кВт·ч
    load_factor = 0.3
    
    fig, ax = plt.subplots(figsize=(12, 7))
    
    results = {t: run(Config(topology=t)) for t in TOPS}
    
    widths = np.arange(len(TOPS))
    capex_vals = []
    loss_vals = []
    ens_vals = []
    
    for t in TOPS:
        r = results[t]
        # Расчёт потерь
        total_loss = 0
        cfg = Config()
        for k, e in enumerate(r["edges"]):
            length = (len(e["path"]) - 1) * cfg.cell_km
            sec = r["secs"][k]
            I = r["flows_normal"][k] / (np.sqrt(3) * cfg.U_nom)
            from model import cab
            R = cab(sec)[3] * length
            total_loss += 3 * I**2 * R / 1000
        
        annual_loss_cost = total_loss * 8760 * load_factor * energy_price / 1000  # тыс.руб
        capex = r["capex"]  # тыс.руб
        ens_cost = r["ens"] * years * energy_price / 1000  # тыс.руб
        
        capex_vals.append(capex)
        loss_vals.append(annual_loss_cost * years)
        ens_vals.append(ens_cost)
    
    b1 = ax.bar(widths, capex_vals, label="Капитальные затраты",
               color="#2ECC71", edgecolor="black", linewidth=0.5)
    b2 = ax.bar(widths, loss_vals, bottom=capex_vals,
               label=f"Потери энергии ({years} лет)",
               color="#F39C12", edgecolor="black", linewidth=0.5)
    b3 = ax.bar(widths, ens_vals,
               bottom=[c+l for c, l in zip(capex_vals, loss_vals)],
               label=f"Ущерб от ENS ({years} лет)",
               color="#E74C3C", edgecolor="black", linewidth=0.5)
    
    # Подпись итогов
    for i, (c, l, e) in enumerate(zip(capex_vals, loss_vals, ens_vals)):
        total = c + l + e
        ax.text(i, total + 2000, f"{total:.0f}",
               ha="center", fontsize=10, fontweight="bold")
    
    ax.set_xticks(widths)
    ax.set_xticklabels([TOPO_NAMES[t] for t in TOPS], fontsize=11)
    ax.set_ylabel("Полная стоимость (TCO), тыс.руб", fontsize=12)
    ax.set_title(f"Полная стоимость жизненного цикла ({years} лет)",
                fontsize=14, fontweight="bold", pad=15)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=11, loc="upper left")
    
    plt.tight_layout()
    fig.savefig("output/fig09_tco_lifecycle.png", dpi=200, bbox_inches='tight')
    plt.close()
    print("✓ Рис. 9: TCO жизненного цикла")

# ============================================================
# ГРАФИК 10: Сводная таблица-heatmap
# ============================================================
def plot_heatmap():
    results = {t: run(Config(topology=t)) for t in TOPS}
    
    metrics = ["Длина, км", "Капзатраты,\nтыс.руб", "ENS,\nкВт·ч/год",
               "Макс ΔU, %", "Надёжность,\n%", "Среднее\nсечение, мм²"]
    
    data = []
    for t in TOPS:
        r = results[t]
        avg_sec = np.mean(r["secs"])
        data.append([
            r["length"],
            r["capex"] / 1000,  # млн руб
            r["ens"],
            r["max_du"],
            r["reliab"] * 100,
            avg_sec
        ])
    
    data = np.array(data)
    
    fig, ax = plt.subplots(figsize=(12, 6))
    
    # Нормализация по столбцам
    data_norm = np.zeros_like(data)
    for j in range(data.shape[1]):
        col = data[:, j]
        if col.max() != col.min():
            data_norm[:, j] = (col - col.min()) / (col.max() - col.min())
        else:
            data_norm[:, j] = 0.5
    
    # Инверсия для надёжности (чем больше — тем лучше)
    data_norm[:, 4] = 1 - data_norm[:, 4]
    
    cmap = plt.cm.RdYlGn_r  # красный=плохо, зелёный=хорошо
    im = ax.imshow(data_norm, cmap=cmap, aspect="auto", vmin=0, vmax=1)
    
    ax.set_xticks(range(len(metrics)))
    ax.set_xticklabels(metrics, fontsize=11)
    ax.set_yticks(range(len(TOPS)))
    ax.set_yticklabels([TOPO_NAMES[t] for t in TOPS], fontsize=11)
    
    # Подпись реальных значений
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            val = data[i, j]
            text_color = "white" if data_norm[i, j] > 0.6 else "black"
            if j == 1:
                text = f"{val:.1f} млн"
            elif j == 0:
                text = f"{val:.1f}"
            elif j == 2:
                text = f"{val:.0f}"
            elif j == 3:
                text = f"{val:.2f}%"
            elif j == 4:
                text = f"{val:.3f}%"
            else:
                text = f"{val:.0f}"
            ax.text(j, i, text, ha="center", va="center",
                   color=text_color, fontsize=10, fontweight="bold")
    
    ax.set_title("Сводная оценка топологий (зелёный = лучший, красный = худший)",
                fontsize=14, fontweight="bold", pad=20)
    
    cbar = fig.colorbar(im, ax=ax, shrink=0.8)
    cbar.set_label("Нормированное качество (0=лучшее, 1=худшее)", fontsize=10)
    
    plt.tight_layout()
    fig.savefig("output/fig10_heatmap_summary.png", dpi=200, bbox_inches='tight')
    plt.close()
    print("✓ Рис. 10: Сводный heatmap")

# ============================================================
# ГЛАВНЫЙ ЗАПУСК
# ============================================================
if __name__ == "__main__":
    print("=" * 60)
    print("ИССЛЕДОВАТЕЛЬСКАЯ ЧАСТЬ: генерация 10 графиков")
    print("=" * 60)
    
    plot_topology_schemes()
    plot_metrics_comparison()
    plot_radar()
    plot_cable_loading()
    plot_flow_accumulation()
    plot_scaling()
    plot_obstacle_sensitivity()
    plot_pareto()
    plot_tco()
    plot_heatmap()
    
    print("=" * 60)
    print("✅ ВСЕ 10 ГРАФИКОВ СОЗДАНЫ в папке output/")
    print("   - schemes/fig01_topology_principles.png (принципы)")
    print("   - fig02_metrics_comparison.png")
    print("   - fig03_radar_comparison.png")
    print("   - fig04_cable_loading.png")
    print("   - fig05_flow_accumulation.png")
    print("   - fig06_scaling_tps.png")
    print("   - fig07_obstacle_sensitivity.png")
    print("   - fig08_pareto_front.png")
    print("   - fig09_tco_lifecycle.png")
    print("   - fig10_heatmap_summary.png")
    print("=" * 60)