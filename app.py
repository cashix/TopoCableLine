import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import matplotlib.pyplot as plt
import numpy as np
import math
import random
from config import Config, CABLES
from model import run, TOPO_NAMES, Grid, astar, cab

st.set_page_config(page_title="Расчёт КЛ 10 кВ", layout="wide")

st.title("🔌 Оптимизация кабельных линий 10 кВ")
st.markdown("Интерактивный расчёт с детальным анализом электрических параметров")

def filter_obstacles(obstacles, source, tps):
    occupied = {tuple(source)}
    for t in tps:
        occupied.add((t[0], t[1]))
    return [o for o in obstacles if tuple(o) not in occupied]

st.sidebar.header("⚙️ Параметры сети")

st.sidebar.subheader("Параметры поля")
W = st.sidebar.slider("Ширина сетки", 10, 30, 20)
H = st.sidebar.slider("Высота сетки", 10, 30, 20)
cell_km = st.sidebar.slider("Масштаб клетки (км)", 0.1, 2.0, 0.5, 0.1)

st.sidebar.subheader("Источник питания")
source_x = st.sidebar.number_input("X координата источника", 0, W-1, 2)
source_y = st.sidebar.number_input("Y координата источника", 0, H-1, 2)
source = (source_y, source_x)

st.sidebar.subheader("Трансформаторные подстанции")
n_tps = st.sidebar.number_input("Количество ТП", 2, 10, 5)
tps_data = []
for i in range(n_tps):
    col1, col2, col3 = st.sidebar.columns(3)
    with col1:
        default_x = min(2 + (i * 3) % (W - 4), W - 1)
        x = st.number_input(f"ТП{i+1} X", 0, W-1, default_x, key=f"tp_x_{i}")
    with col2:
        default_y = min(2 + (i * 5) % (H - 4), H - 1)
        y = st.number_input(f"ТП{i+1} Y", 0, H-1, default_y, key=f"tp_y_{i}")
    with col3:
        s = st.number_input(f"ТП{i+1} кВА", 100, 2500, 400, key=f"tp_s_{i}")
    tps_data.append((y, x, s))

st.sidebar.subheader("Препятствия")
obstacle_mode = st.sidebar.radio("Режим препятствий", ["Нет", "Случайные", "Заданный квадрат"], 0)
obstacles = []

if obstacle_mode == "Случайные":
    density = st.sidebar.slider("Плотность препятствий", 0.0, 0.3, 0.10, 0.05)
    n_obs = int(W * H * density)
    occupied = {(source[0], source[1])} | {(t[0], t[1]) for t in tps_data}
    buffer_cells = set()
    for r, c in occupied:
        for dr in [-1, 0, 1]:
            for dc in [-1, 0, 1]:
                if 0 <= r+dr < H and 0 <= c+dc < W:
                    buffer_cells.add((r+dr, c+dc))
    available_cells = [(r, c) for r in range(H) for c in range(W) if (r, c) not in occupied and (r, c) not in buffer_cells]
    if available_cells and n_obs > 0:
        np.random.seed(42)
        n_obs = min(n_obs, len(available_cells))
        chosen = np.random.choice(len(available_cells), n_obs, replace=False)
        obstacles = [available_cells[i] for i in chosen]
elif obstacle_mode == "Заданный квадрат":
    obs_size = st.sidebar.slider("Размер квадрата", 2, min(W, H)//2, 4)
    obs_x = st.sidebar.slider("X левого верхнего угла", 0, W-obs_size, W//2 - obs_size//2)
    obs_y = st.sidebar.slider("Y левого верхнего угла", 0, H-obs_size, H//2 - obs_size//2)
    raw_obstacles = [(r, c) for r in range(obs_y, obs_y+obs_size) for c in range(obs_x, obs_x+obs_size)]
    obstacles = filter_obstacles(raw_obstacles, source, tps_data)

st.sidebar.subheader("Методика расчёта")
du_limit = st.sidebar.slider("Предел ΔU (%)", 3.0, 8.0, 5.0, 0.5)
cos_phi = st.sidebar.slider("cos φ", 0.80, 0.98, 0.92, 0.02)
reserve_check = st.sidebar.checkbox("Учитывать послеаварийный режим", True)
econ = st.sidebar.checkbox("Экономическая плотность тока", False)

st.sidebar.subheader("Надёжность")
lambda_km = st.sidebar.slider("λ отказов (1/км·год)", 0.01, 0.20, 0.05, 0.01)
t_repair = st.sidebar.slider("Время ремонта (ч)", 4.0, 48.0, 24.0, 4.0)
t_switch = st.sidebar.slider("Время переключения (ч)", 0.5, 4.0, 1.0, 0.5)

st.sidebar.subheader("Экономика")
trench_price = st.sidebar.slider("Прокладка (тыс.руб/км)", 500, 3000, 1000, 100)
energy_price = st.sidebar.slider("Цена электроэнергии (руб/кВт·ч)", 2.0, 10.0, 5.0, 0.5)

calc_button = st.sidebar.button("🚀 Рассчитать", type="primary", use_container_width=True)

if calc_button or "last_results" not in st.session_state:
    with st.spinner("Выполняется расчёт..."):
        results = {}
        errors = {}
        for topo in ("radial", "double", "trunk", "mst", "ring"):
            cfg = Config(W=W, H=H, cell_km=cell_km, obstacles=obstacles, source=source, tps=tps_data, topology=topo, reserve_check=reserve_check, du_limit=du_limit, cos_phi=cos_phi, econ=econ, lambda_km=lambda_km, t_repair=t_repair, t_switch=t_switch, trench_price=trench_price)
            try:
                r = run(cfg)
                results[topo] = r
                if r is None:
                    errors[topo] = "Алгоритм не смог найти путь"
            except Exception as e:
                results[topo] = None
                errors[topo] = str(e)
        st.session_state.last_results = results
        st.session_state.errors = errors
        st.session_state.config = Config(W=W, H=H, cell_km=cell_km, obstacles=obstacles, source=source, tps=tps_data)

def random_cfg(seed, n_tp, p_obs, W_val=20, H_val=20, topology="mst"):
    rnd = random.Random(seed)
    cells = [(r, c) for r in range(H_val) for c in range(W_val)]
    rnd.shuffle(cells)
    k = int(p_obs * W_val * H_val)
    k = min(k, len(cells) - n_tp - 1)
    source_rnd = cells[k]
    tps_rnd = [(r, c, rnd.choice([250, 400, 630])) for r, c in cells[k+1:k+1+n_tp]]
    return Config(W=W_val, H=H_val, cell_km=0.5, obstacles=cells[:k], source=source_rnd, tps=tps_rnd, topology=topology, reserve_check=True, du_limit=5.0, cos_phi=0.92, U_nom=10.0, econ=False, j_ec=1.0, lambda_km=0.05, t_repair=24.0, t_switch=1.0, trench_price=1000.0)

@st.cache_data(show_spinner=False)
def run_research_experiment(n_tps_list, densities_list, n_seeds):
    TOPS = ("radial", "double", "trunk", "mst", "ring")
    scaling_data = {t: {"n": [], "capex": [], "length": [], "ens": [], "reliab": []} for t in TOPS}
    for n_tp in n_tps_list:
        for t in TOPS:
            caps, lens, enss, rels = [], [], [], []
            for seed in range(n_seeds):
                r = run(random_cfg(seed, n_tp, 0.15, topology=t))
                if r:
                    caps.append(r["capex"])
                    lens.append(r["length"])
                    enss.append(r["ens"])
                    rels.append(r["reliab"])
            if caps:
                scaling_data[t]["n"].append(n_tp)
                scaling_data[t]["capex"].append(sum(caps) / len(caps))
                scaling_data[t]["length"].append(sum(lens) / len(lens))
                scaling_data[t]["ens"].append(sum(enss) / len(enss))
                scaling_data[t]["reliab"].append(sum(rels) / len(rels))
    sensitivity_data = {t: {"density": [], "capex": [], "length": []} for t in TOPS}
    for p in densities_list:
        for t in TOPS:
            caps, lens = [], []
            for seed in range(n_seeds):
                r = run(random_cfg(seed, 6, p, topology=t))
                if r:
                    caps.append(r["capex"])
                    lens.append(r["length"])
            if caps:
                sensitivity_data[t]["density"].append(p * 100)
                sensitivity_data[t]["capex"].append(sum(caps) / len(caps))
                sensitivity_data[t]["length"].append(sum(lens) / len(lens))
    pareto_data = []
    for t in TOPS:
        for seed in range(n_seeds * 2):
            r = run(random_cfg(seed, 6, 0.15, topology=t))
            if r:
                pareto_data.append({"topo": t, "capex": r["capex"], "reliab": r["reliab"] * 100, "ens": r["ens"]})
    tco_data = []
    energy_price_local = 5.0
    years = 25
    load_factor = 0.3
    for t in TOPS:
        cfg = Config(topology=t)
        r = run(cfg)
        if r:
            total_loss = 0
            for k, e in enumerate(r["edges"]):
                length = (len(e["path"]) - 1) * cfg.cell_km
                sec = r["secs"][k]
                I = r["flows_normal"][k] / (3**0.5 * cfg.U_nom) if r["flows_normal"][k] > 0 else 0
                cable_p = cab(sec)
                R = cable_p[3] * length
                total_loss += 3 * I**2 * R / 1000
            capex_val = r["capex"]
            loss_cost = total_loss * 8760 * load_factor * energy_price_local / 1000 * years
            ens_cost = r["ens"] * years * energy_price_local / 1000
            tco_data.append({"topo": t, "capex": capex_val, "loss_cost": loss_cost, "ens_cost": ens_cost, "total": capex_val + loss_cost + ens_cost})
    return {"scaling": scaling_data, "sensitivity": sensitivity_data, "pareto": pareto_data, "tco": tco_data}

if "last_results" in st.session_state:
    results = st.session_state.last_results
    errors = st.session_state.get("errors", {})
    cfg = st.session_state.config
    valid_results = {k: v for k, v in results.items() if v is not None}
    
    if not valid_results:
        st.error("❌ Не удалось построить ни одну из топологий!")
    else:
        tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs(["🗺️ Карта", "📊 Сравнение", "⚡ Электрика", "📋 Детали", "📈 Графики", "🔬 Исследование", "📖 Руководство"])
        
        with tab1:
            st.subheader("Визуализация трасс")
            valid_topos = [t for t in results.keys() if results[t] is not None]
            selected_topo = st.selectbox("Топология", valid_topos, format_func=lambda x: TOPO_NAMES[x])
            r = results[selected_topo]
            if r:
                fig, ax = plt.subplots(figsize=(10, 10))
                for (rr, cc) in cfg.obstacles:
                    ax.add_patch(plt.Rectangle((cc, rr), 1, 1, color="black", alpha=0.4))
                colors = plt.cm.Set1.colors
                for idx, e in enumerate(r["edges"]):
                    x_coords = [c + 0.5 for (_, c) in e["path"]]
                    y_coords = [q + 0.5 for (q, _) in e["path"]]
                    color = colors[idx % len(colors)]
                    ax.plot(x_coords, y_coords, "-o", ms=4, lw=2.5, color=color, alpha=0.8)
                    mid = e["path"][len(e["path"]) // 2]
                    ax.annotate(f"{r['secs'][idx]} мм²", (mid[1] + 0.6, mid[0] + 0.4), fontsize=9, color="darkred", fontweight="bold", bbox=dict(boxstyle="round,pad=0.3", facecolor="lightyellow", alpha=0.9))
                for i, (rr, cc) in enumerate(r["points"]):
                    if i == 0:
                        ax.plot(cc + 0.5, rr + 0.5, "s", ms=18, color="gold", markeredgecolor="black", markeredgewidth=2)
                        ax.annotate("ИП", (cc + 0.5, rr + 0.5), fontsize=11, ha="center", va="center", fontweight="bold")
                    else:
                        ax.plot(cc + 0.5, rr + 0.5, "s", ms=15, color="red", markeredgecolor="darkred", markeredgewidth=1.5)
                        ax.annotate(f"ТП{i}", (cc + 0.5, rr + 0.5), fontsize=9, ha="center", va="bottom", xytext=(0, 5), textcoords="offset points", fontweight="bold")
                ax.set_xlim(0, cfg.W)
                ax.set_ylim(cfg.H, 0)
                ax.set_xticks(range(cfg.W + 1))
                ax.set_yticks(range(cfg.H + 1))
                ax.grid(alpha=0.3)
                ax.set_title(f"{TOPO_NAMES[selected_topo]}", fontsize=14, fontweight="bold")
                st.pyplot(fig)
        
        with tab2:
            st.subheader("Сравнение топологий")
            df_data = []
            for topo, r in valid_results.items():
                df_data.append({"Топология": TOPO_NAMES[topo], "Длина (км)": round(r["length"], 1), "Капзатраты (тыс.руб)": int(r["capex"]), "ENS (кВт·ч/год)": round(r["ens"], 1), "Макс. ΔU (%)": round(r["max_du"], 2), "Надёжность": f"{r['reliab']*100:.4f}%"})
            df = pd.DataFrame(df_data)
            st.dataframe(df, use_container_width=True, hide_index=True)
            col1, col2 = st.columns(2)
            with col1:
                fig1 = px.bar(df, x="Топология", y="Капзатраты (тыс.руб)", title="Капитальные затраты", color="Капзатраты (тыс.руб)", color_continuous_scale="RdYlGn_r")
                st.plotly_chart(fig1, use_container_width=True)
            with col2:
                fig2 = px.bar(df, x="Топология", y="ENS (кВт·ч/год)", title="Недоотпуск энергии", color="ENS (кВт·ч/год)", color_continuous_scale="Reds")
                st.plotly_chart(fig2, use_container_width=True)
        
        with tab3:
            st.subheader("⚡ Электрические параметры")
            elec_topo = st.selectbox("Топология для анализа", valid_topos, format_func=lambda x: TOPO_NAMES[x], key="elec")
            r = results[elec_topo]
            if r:
                st.markdown(f"### {TOPO_NAMES[elec_topo]} — электрический анализ")
                def calculate_tree_flows(edges, loads, n):
                    adj = [[] for _ in range(n)]
                    for k, e in enumerate(edges):
                        adj[e["u"]].append((e["v"], k))
                        adj[e["v"]].append((e["u"], k))
                    parent = {0: None}
                    order = [0]
                    for v in order:
                        for w, k in adj[v]:
                            if w not in parent:
                                parent[w] = (v, k)
                                order.append(w)
                    sub = [loads.get(i, 0.0) for i in range(n)]
                    flow = [0.0] * len(edges)
                    for v in reversed(order):
                        if v:
                            p, k = parent[v]
                            flow[k] = sub[v]
                            sub[p] += sub[v]
                    return flow
                if elec_topo in ["radial"]:
                    edge_flows = [r['loads'].get(e["v"], 0) for e in r["edges"]]
                elif elec_topo in ["trunk", "mst"]:
                    edge_flows = calculate_tree_flows(r["edges"], r['loads'], len(r["points"]))
                elif elec_topo == "ring":
                    m = len(r["edges"])
                    cyc = [e["u"] for e in r["edges"]]
                    edge_flows = [r['loads'].get(cyc[(k+1) % m], 0) / 2 for k in range(m)]
                elif elec_topo == "double":
                    edge_flows = [r['loads'].get(e.get("tp", e["v"]), 0) / 2 for e in r["edges"]]
                edges_elec = []
                total_power_loss = 0
                total_reactive_power = 0
                total_apparent_power = sum(r['loads'].values())
                U_nom = cfg.U_nom if hasattr(cfg, 'U_nom') else 10.0
                cos_phi = cfg.cos_phi
                for idx, e in enumerate(r["edges"]):
                    length = (len(e["path"]) - 1) * cfg.cell_km
                    sec = r["secs"][idx]
                    flow_power = edge_flows[idx] if idx < len(edge_flows) else 0
                    I_line = flow_power / (math.sqrt(3) * U_nom) if flow_power > 0 else 0
                    cable_params = cab(sec)
                    r0 = cable_params[3]
                    x0 = cable_params[4]
                    I_allow = cable_params[1]
                    R = r0 * length
                    X = x0 * length
                    sin_phi = math.sqrt(1 - cos_phi**2)
                    dU_kV = math.sqrt(3) * I_line * (R * cos_phi + X * sin_phi) / 1000
                    dU_percent = (dU_kV / U_nom) * 100
                    P_loss_kW = 3 * I_line**2 * R / 1000
                    total_power_loss += P_loss_kW
                    Q_loss_kVAr = 3 * I_line**2 * X / 1000
                    total_reactive_power += Q_loss_kVAr
                    loading_percent = (I_line / I_allow) * 100 if I_allow > 0 else 0
                    edges_elec.append({"Участок": f"{e['u']} → {e['v']}", "Длина (км)": round(length, 2), "Сечение (мм²)": sec, "Мощность (кВА)": round(flow_power, 1), "Ток (А)": round(I_line, 1), "I доп (А)": I_allow, "Загрузка (%)": round(loading_percent, 1), "ΔU (%)": round(dU_percent, 2), "R (Ом)": round(R, 3), "X (Ом)": round(X, 3), "ΔP (кВт)": round(P_loss_kW, 2), "ΔQ (кВАр)": round(Q_loss_kVAr, 2)})
                st.markdown("#### Параметры участков")
                edges_df = pd.DataFrame(edges_elec)
                st.dataframe(edges_df, use_container_width=True, hide_index=True)
                st.markdown("#### Сводные показатели")
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Общая мощность", f"{total_apparent_power:.0f} кВА")
                with col2:
                    loss_percent = (total_power_loss / total_apparent_power * 100) if total_apparent_power > 0 else 0
                    st.metric("Суммарные потери P", f"{total_power_loss:.2f} кВт", delta=f"{loss_percent:.2f}%", delta_color="inverse")
                with col3:
                    st.metric("Суммарные потери Q", f"{total_reactive_power:.2f} кВАр")
                with col4:
                    avg_loading = sum(e["Загрузка (%)"] for e in edges_elec) / len(edges_elec) if edges_elec else 0
                    st.metric("Средняя загрузка", f"{avg_loading:.1f} %")
        
        with tab4:
            st.subheader("📋 Детальный отчёт")
            detail_topo = st.selectbox("Топология", valid_topos, format_func=lambda x: TOPO_NAMES[x], key="detail")
            r = results[detail_topo]
            if r:
                st.markdown(f"### {TOPO_NAMES[detail_topo]} топология")
                col1, col2, col3 = st.columns(3)
                col1.markdown(f"**Длина сети:** {r['length']:.2f} км")
                col2.markdown(f"**Участков:** {len(r['edges'])}")
                col3.markdown(f"**Мощность:** {sum(r['loads'].values()):.0f} кВА")
        
        with tab5:
            st.subheader("📈 Графики для анализа")
            if len(valid_results) >= 2:
                radar_data = []
                max_length = max([r["length"] for r in valid_results.values()])
                max_capex = max([r["capex"] for r in valid_results.values()])
                max_ens = max([r["ens"] for r in valid_results.values()])
                for topo, r in valid_results.items():
                    radar_data.append({"Топология": TOPO_NAMES[topo], "Длина": r["length"] / max_length if max_length > 0 else 0, "Капзатраты": r["capex"] / max_capex if max_capex > 0 else 0, "ENS": r["ens"] / max_ens if max_ens > 0 else 0, "Надёжность": r["reliab"]})
                fig = go.Figure()
                for data in radar_data:
                    fig.add_trace(go.Scatterpolar(r=[data["Длина"], data["Капзатраты"], data["ENS"], data["Надёжность"], data["Длина"]], theta=["Длина", "Капзатраты", "ENS", "Надёжность", "Длина"], fill='toself', name=data["Топология"], opacity=0.6))
                fig.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, 1])), title="Многокритериальное сравнение")
                st.plotly_chart(fig, use_container_width=True)
        
        with tab6:
            st.subheader("🔬 Исследовательские эксперименты")
            st.markdown("Масштабные исследования для анализа закономерностей")
            st.markdown("### ⚙️ Параметры исследования")
            col1, col2, col3 = st.columns(3)
            with col1:
                n_tps_range = st.slider("Диапазон числа ТП", 3, 10, (3, 8))
            with col2:
                n_seeds = st.slider("Количество случайных сценариев", 3, 15, 5)
            with col3:
                max_density = st.slider("Макс. плотность препятствий (%)", 5, 30, 20)
            n_tps_list = list(range(n_tps_range[0], n_tps_range[1] + 1))
            densities_list = [p / 100 for p in range(0, max_density + 1, 5)]
            run_research = st.button("🚀 Запустить исследование", type="primary", use_container_width=True)
            if run_research:
                with st.spinner("Выполняется серия расчётов..."):
                    research_results = run_research_experiment(tuple(n_tps_list), tuple(densities_list), n_seeds)
                    st.session_state.research_results = research_results
            if "research_results" in st.session_state:
                res = st.session_state.research_results
                st.markdown("---")
                st.markdown("### 📈 Эксперимент 1: Масштабирование по числу ТП")
                scaling = res["scaling"]
                valid_topos_s = [t for t in scaling if scaling[t]["n"]]
                if valid_topos_s:
                    fig_capex = go.Figure()
                    for t in valid_topos_s:
                        fig_capex.add_trace(go.Scatter(x=scaling[t]["n"], y=scaling[t]["capex"], mode='lines+markers', name=TOPO_NAMES[t], line=dict(width=2.5), marker=dict(size=8)))
                    fig_capex.update_layout(title="Капитальные затраты vs число ТП", xaxis_title="Количество ТП", yaxis_title="Капзатраты, тыс.руб")
                    st.plotly_chart(fig_capex, use_container_width=True)
        
        with tab7:
            st.subheader("📖 Полное руководство по использованию")
            st.markdown("Интерактивное руководство по расчёту кабельных линий 10 кВ")
            
            # ===== РАЗДЕЛ 1: ОБЩИЕ ПРИНЦИПЫ =====
            with st.expander("🎯 1. Общие принципы работы приложения", expanded=True):
                st.markdown("""
                ### Что делает это приложение
                
                Программа автоматически рассчитывает **оптимальную схему соединения** трансформаторных подстанций (ТП) 
                с источником питания, учитывая:
                - Географию (препятствия, расстояния)
                - Электрические параметры (токи, потери напряжения)
                - Экономику (стоимость кабелей, прокладки)
                - Надёжность (резервирование, послеаварийные режимы)
                
                ### Основные шаги работы
                
                1. **Задайте параметры сети** в левой панели (sidebar)
                2. **Нажмите "Рассчитать"** для запуска расчёта
                3. **Просмотрите результаты** на вкладках приложения
                4. **Сравните топологии** и выберите оптимальную
                
                ### Структура приложения
                
                | Вкладка | Назначение |
                |---------|-----------|
                | 🗺️ Карта | Визуализация трасс кабельных линий |
                | 📊 Сравнение | Таблица и графики сравнения всех топологий |
                | ⚡ Электрика | Детальный электрический анализ |
                | 📋 Детали | Подробный отчёт по выбранной топологии |
                | 📈 Графики | Радарная диаграмма и фронт Парето |
                | 🔬 Исследование | Масштабные эксперименты |
                | 📖 Руководство | Это руководство |
                """)
            
            # ===== РАЗДЕЛ 2: ПАРАМЕТРЫ СЕТИ =====
            with st.expander("⚙️ 2. Параметры сети (левая панель)"):
                st.markdown("""
                ### Параметры поля
                
                | Параметр | Описание | Рекомендации |
                |----------|----------|--------------|
                | **Ширина сетки** | Количество клеток по горизонтали | 10-30, зависит от масштаба |
                | **Высота сетки** | Количество клеток по вертикали | 10-30, зависит от масштаба |
                | **Масштаб клетки** | Реальное расстояние одной клетки (км) | 0.1-2.0 км |
                
                **Пример:** сетка 20×20 с масштабом 0.5 км = территория 10×10 км
                
                ### Источник питания
                
                Координаты (X, Y) расположения источника 10 кВ (например, ПС 110/10 кВ).
                
                **Важно:** источник должен быть доступен для всех ТП (не заблокирован препятствиями).
                
                ### Трансформаторные подстанции (ТП)
                
                Для каждой ТП задаются:
                - **Координаты** (X, Y) на сетке
                - **Мощность** (кВА) — типовые значения: 250, 400, 630, 1000 кВА
                
                **Рекомендации:**
                - Минимум 2 ТП (иначе нет смысла в оптимизации)
                - Максимум 10 ТП (для быстрого расчёта)
                - Размещайте ТП равномерно по территории
                
                ### Препятствия
                
                Три режима создания препятствий:
                
                1. **Нет** — чистое поле, идеальный случай
                2. **Случайные** — автоматически генерируются с заданной плотностью
                3. **Заданный квадрат** — прямоугольная зона препятствий
                
                **Плотность препятствий** (0-30%):
                - 0% — открытая местность
                - 10-15% — городская застройка
                - 20-30% — плотная застройка, промышленная зона
                
                **Важно:** препятствия не должны полностью блокировать пути между источником и ТП.
                """)
            
            # ===== РАЗДЕЛ 3: МЕТОДИКА РАСЧЁТА =====
            with st.expander("📐 3. Методика расчёта"):
                st.markdown("""
                ### Выбор сечения кабеля
                
                Сечение выбирается по трём критериям (в порядке приоритета):
                
                #### 1. По допустимому току (основной критерий)
                
                **Формула:**
                ```
                I_расч = S_кВА / (√3 × U_ном)
                ```
                
                где:
                - `I_расч` — расчётный ток, А
                - `S_кВА` — мощность через участок, кВА
                - `U_ном` — номинальное напряжение (10 кВ)
                
                **Условие:** `I_расч ≤ I_доп` (допустимый ток кабеля)
                
                #### 2. Проверка по потере напряжения
                
                **Формула:**
                ```
                ΔU% = (P×R + Q×X) / (10 × U²)
                ```
                
                где:
                - `P, Q` — активная и реактивная мощность
                - `R, X` — активное и реактивное сопротивление участка
                - `U` — напряжение
                
                **Условие:** `ΔU% ≤ ΔU_доп` (обычно 5%)
                
                #### 3. Экономическая плотность тока (опционально)
                
                **Формула:**
                ```
                S_эк = I_расч / j_эк
                ```
                
                где `j_эк` — экономическая плотность тока (обычно 1.0-1.3 А/мм²)
                
                ### Расчёт потерь напряжения
                
                Для каждого участка:
                ```
                R = r₀ × L  (Ом)
                X = x₀ × L  (Ом)
                ```
                
                где:
                - `r₀, x₀` — удельные сопротивления кабеля (Ом/км)
                - `L` — длина участка (км)
                
                ### Расчёт надёжности (ENS)
                
                **Формула:**
                ```
                ENS = Σ(λ × L × t × S × cosφ)
                ```
                
                где:
                - `λ` — интенсивность отказов (1/км·год)
                - `L` — длина участка (км)
                - `t` — время восстановления (ч)
                - `S` — мощность потребителей (кВА)
                - `cosφ` — коэффициент мощности
                
                **Интерпретация:**
                - ENS = 0 — идеальная надёжность
                - ENS < 1000 кВт·ч/год — высокая надёжность
                - ENS > 10000 кВт·ч/год — низкая надёжность
                """)
            
            # ===== РАЗДЕЛ 4: ТОПОЛОГИИ =====
            with st.expander("🔗 4. Типы топологий и их особенности"):
                st.markdown("""
                ### 1. Радиальная схема
                
                **Принцип:** каждая ТП соединяется отдельной линией с источником.
                
                **Плюсы:**
                - Простая структура
                - Независимость ТП друг от друга
                - Простой расчёт
                
                **Минусы:**
                - Большая суммарная длина кабелей
                - Нет резервирования
                - Высокий ENS
                
                **Применение:** потребители 3 категории (склады, временные объекты)
                
                ---
                
                ### 2. Двухлучевая схема
                
                **Принцип:** к каждой ТП прокладываются два независимых кабеля от источника.
                
                **Плюсы:**
                - Максимальная надёжность (ENS ≈ 0)
                - При отказе одного луча второй несёт нагрузку
                - Подходит для критических объектов
                
                **Минусы:**
                - Двойная длина кабелей
                - Высокая стоимость (в 2-3 раза дороже MST)
                - Сложная коммутация
                
                **Применение:** потребители 1 категории (больницы, ЦОД, критическая инфраструктура)
                
                ---
                
                ### 3. Магистральная схема
                
                **Принцип:** одна линия проходит через все ТП последовательно.
                
                **Плюсы:**
                - Минимальная длина кабелей
                - Простая структура
                
                **Минусы:**
                - Нагрузка накапливается к источнику → большие сечения
                - Высокие потери напряжения
                - При отказе магистрали все последующие ТП теряют питание
                
                **Применение:** редко используется из-за проблем с ΔU
                
                ---
                
                ### 4. Дерево (MST — Minimum Spanning Tree)
                
                **Принцип:** оптимальная древовидная структура с минимальной суммарной длиной.
                
                **Плюсы:**
                - Минимальные капзатраты
                - Минимальная длина кабелей
                - Эффективное использование материалов
                
                **Минусы:**
                - Нет резервирования
                - При отказе участка все "нижестоящие" ТП теряют питание
                - Средний ENS
                
                **Применение:** потребители 3 категории, временные схемы
                
                ---
                
                ### 5. Кольцевая схема
                
                **Принцип:** замкнутый контур, проходящий через все ТП.
                
                **Плюсы:**
                - Резервирование через другую сторону кольца
                - Низкий ENS (в 10-20 раз меньше MST)
                - Оптимальный баланс стоимости и надёжности
                
                **Минусы:**
                - Длина на 30-50% больше MST
                - Сложнее расчёт потоков
                
                **Применение:** потребители 2 категории (жилые районы, офисы)
                
                ---
                
                ### Сравнительная таблица
                
                | Топология | Длина | Стоимость | ENS | Надёжность | Применение |
                |-----------|-------|-----------|-----|------------|------------|
                | Радиальная | Высокая | Средняя | Высокий | Низкая | 3 категория |
                | Двухлучевая | Очень высокая | Очень высокая | Очень низкий | Очень высокая | 1 категория |
                | Магистральная | Минимальная | Средняя | Очень высокий | Очень низкая | Редко |
                | Дерево (MST) | Минимальная | Минимальная | Средний | Низкая | 3 категория |
                | Кольцевая | Средняя | Средняя+ | Низкий | Высокая | 2 категория |
                """)
            
            # ===== РАЗДЕЛ 5: ИНТЕРПРЕТАЦИЯ РЕЗУЛЬТАТОВ =====
            with st.expander("📊 5. Как читать результаты"):
                st.markdown("""
                ### Вкладка "🗺️ Карта"
                
                **Что показывает:**
                - Жёлтый квадрат — источник питания
                - Красные квадраты — трансформаторные подстанции (ТП)
                - Чёрные клетки — препятствия
                - Цветные линии — трассы кабельных линий
                - Числа на линиях — сечения кабелей (мм²)
                
                **Как интерпретировать:**
                - Чем короче линии — тем дешевле
                - Чем больше сечение — тем выше ток через участок
                - Линии не должны пересекать препятствия
                
                ---
                
                ### Вкладка "📊 Сравнение"
                
                **Таблица сравнения:**
                
                | Показатель | Единицы | Что означает |
                |------------|---------|--------------|
                | **Длина** | км | Суммарная длина всех кабелей |
                | **Капзатраты** | тыс.руб | Стоимость кабелей + прокладка |
                | **ENS** | кВт·ч/год | Недоотпуск энергии (чем меньше — тем лучше) |
                | **Макс. ΔU** | % | Максимальная потеря напряжения (должна быть ≤ 5%) |
                | **Надёжность** | % | Коэффициент готовности (чем ближе к 100% — тем лучше) |
                
                **Графики:**
                - Столбчатые диаграммы показывают относительное сравнение топологий
                - Цветовая шкала: зелёный = лучше, красный = хуже
                
                ---
                
                ### Вкладка "⚡ Электрика"
                
                **Таблица параметров участков:**
                
                | Параметр | Норма | Что означает |
                |----------|-------|--------------|
                | **Ток (А)** | — | Расчётный ток через участок |
                | **I доп (А)** | — | Допустимый ток для выбранного сечения |
                | **Загрузка (%)** | ≤ 100% | Отношение I_расч / I_доп |
                | **ΔU (%)** | ≤ 5% | Потеря напряжения на участке |
                | **ΔP (кВт)** | — | Потери активной мощности |
                
                **Сводные показатели:**
                - **Общая мощность** — сумма мощностей всех ТП
                - **Суммарные потери P** — общие потери в сети
                - **Средняя загрузка** — средняя загрузка кабелей
                - **Макс. загрузка** — максимальная загрузка (не должна превышать 100%)
                
                **Графики:**
                - Распределение токов по участкам
                - Потери активной мощности
                
                **Экономика потерь:**
                - Годовые потери энергии (кВт·ч)
                - Стоимость потерь в год (руб)
                - Стоимость потерь за 10 лет (руб)
                
                ---
                
                ### Вкладка "📋 Детали"
                
                **Подробный отчёт по выбранной топологии:**
                - Длина сети, количество участков
                - Таблица потребителей (координаты, мощности)
                - Оценка соответствия нормам (ΔU, надёжность)
                - Средняя стоимость 1 км сети
                
                ---
                
                ### Вкладка "📈 Графики"
                
                **Радарная диаграмма:**
                - Показывает многокритериальное сравнение топологий
                - **Чем меньше площадь фигуры — тем лучше топология**
                - Оси: длина, капзатраты, ENS, потери, ΔU
                
                **Фронт Парето:**
                - Scatter plot "Стоимость vs Надёжность"
                - Каждая точка — одна топология
                - **Оптимальные решения находятся на "фронте"** (нижняя левая часть)
                - Позволяет выбрать компромисс между стоимостью и надёжностью
                
                ---
                
                ### Вкладка "🔬 Исследование"
                
                **4 эксперимента:**
                
                1. **Масштабирование** — как меняются показатели с ростом числа ТП (3→10)
                2. **Чувствительность к препятствиям** — влияние плотности застройки
                3. **Фронт Парето** — компромисс "Стоимость vs Надёжность"
                4. **TCO (Total Cost of Ownership)** — полная стоимость за 25 лет
                
                **Как использовать:**
                - Настройте параметры (диапазон ТП, число сценариев)
                - Нажмите "Запустить исследование"
                - Проанализируйте графики и таблицы
                - Сделайте выводы о применимости топологий
                """)
            
            # ===== РАЗДЕЛ 6: ПРИМЕРЫ ИСПОЛЬЗОВАНИЯ =====
            with st.expander("💡 6. Примеры использования"):
                st.markdown("""
                ### Пример 1: Жилой микрорайон (2 категория надёжности)
                
                **Задача:** спроектировать сеть для 5 ТП в жилом районе.
                
                **Настройки:**
                - Сетка: 20×20
                - Масштаб: 0.5 км
                - 5 ТП мощностью 400-630 кВА
                - Препятствия: случайные, плотность 15%
                - Предел ΔU: 5%
                
                **Ожидаемый результат:**
                - **Кольцевая схема** — оптимальный выбор
                - ENS < 2000 кВт·ч/год
                - Капзатраты на 10-20% выше MST, но надёжность в 10 раз выше
                
                ---
                
                ### Пример 2: Промышленная зона (1 категория надёжности)
                
                **Задача:** обеспечить надёжное питание критических объектов.
                
                **Настройки:**
                - Сетка: 15×15
                - Масштаб: 0.3 км
                - 4 ТП мощностью 630-1000 кВА
                - Препятствия: заданный квадрат в центре
                - Учитывать послеаварийный режим: ✓
                
                **Ожидаемый результат:**
                - **Двухлучевая схема** — максимальная надёжность
                - ENS ≈ 0 (практически нулевой недоотпуск)
                - Капзатраты в 2-3 раза выше, но это оправдано для критических объектов
                
                ---
                
                ### Пример 3: Временная строительная площадка (3 категория)
                
                **Задача:** минимизировать затраты для временной схемы.
                
                **Настройки:**
                - Сетка: 10×10
                - Масштаб: 0.2 км
                - 3 ТП мощностью 250-400 кВА
                - Препятствия: нет
                - Предел ΔU: 6% (допускается выше)
                
                **Ожидаемый результат:**
                - **Дерево (MST)** — минимальные затраты
                - ENS высокий, но допустим для временной схемы
                - Быстрый монтаж, минимальные капзатраты
                
                ---
                
                ### Пример 4: Сравнение топологий для отчёта
                
                **Задача:** провести исследование и сделать выводы.
                
                **Настройки:**
                - Используйте вкладку "🔬 Исследование"
                - Диапазон ТП: 3-8
                - Число сценариев: 10
                - Макс. плотность препятствий: 20%
                
                **Анализ:**
                - Посмотрите графики масштабирования
                - Оцените чувствительность к препятствиям
                - Изучите фронт Парето
                - Сравните TCO (полную стоимость за 25 лет)
                
                **Выводы для отчёта:**
                - Какая топология оптимальна по стоимости?
                - Какая обеспечивает лучшую надёжность?
                - Где находится компромисс?
                - Как меняется картина с ростом числа ТП?
                """)
            
            # ===== РАЗДЕЛ 7: КАТАЛОГ КАБЕЛЕЙ =====
            with st.expander("🔌 7. Каталог кабелей"):
                st.markdown("""
                ### Доступные сечения кабелей 10 кВ
                
                | Сечение (мм²) | I доп (А) | Цена (тыс.руб/км) | r₀ (Ом/км) | x₀ (Ом/км) |
                |---------------|-----------|-------------------|------------|------------|
                | 35 | 170 | 900 | 0.868 | 0.100 |
                | 50 | 220 | 1100 | 0.607 | 0.090 |
                | 70 | 270 | 1300 | 0.434 | 0.090 |
                | 95 | 320 | 1600 | 0.320 | 0.085 |
                | 120 | 360 | 1900 | 0.254 | 0.085 |
                | 150 | 405 | 2300 | 0.203 | 0.080 |
                | 185 | 460 | 2800 | 0.164 | 0.080 |
                | 240 | 530 | 3400 | 0.127 | 0.080 |
                
                **Параметры:**
                - **I доп** — допустимый длительный ток (в земле)
                - **Цена** — стоимость кабеля + прокладка
                - **r₀** — удельное активное сопротивление
                - **x₀** — удельное реактивное сопротивление
                
                **Как выбрать сечение:**
                1. Рассчитайте ток: `I = S / (√3 × 10)`
                2. Выберите минимальное сечение с `I_доп ≥ I_расч`
                3. Проверьте потерю напряжения: `ΔU% ≤ 5%`
                4. Если ΔU превышен — увеличьте сечение
                
                **Пример:**
                - Мощность ТП: 630 кВА
                - Ток: `I = 630 / (1.73 × 10) = 36.4 А`
                - Минимальное сечение: 35 мм² (I_доп = 170 А)
                - Загрузка: `36.4 / 170 × 100% = 21.4%` ✓
                """)
            
            # ===== РАЗДЕЛ 8: ЧАСТЫЕ ВОПРОСЫ =====
            with st.expander("❓ 8. Частые вопросы и проблемы"):
                st.markdown("""
                ### Q: Почему некоторые топологии не строятся?
                
                **A:** Алгоритм не может найти путь между источником и ТП из-за препятствий.
                
                **Решение:**
                - Уменьшите плотность препятствий
                - Переставьте ТП дальше от препятствий
                - Увеличьте размер сетки
                
                ---
                
                ### Q: Почему потеря напряжения превышает 5%?
                
                **A:** Участки слишком длинные или сечения слишком малы.
                
                **Решение:**
                - Программа автоматически увеличивает сечения (до 4 итераций)
                - Если всё равно превышает — разделите сеть на секции
                - Для магистральной схемы это частая проблема
                
                ---
                
                ### Q: Почему двухлучевая схема такая дорогая?
                
                **A:** Потому что прокладывается двойное количество кабелей (два луча к каждой ТП).
                
                **Компромисс:**
                - Высокая стоимость оправдана для 1 категории надёжности
                - Для 2-3 категории используйте кольцевую или MST
                
                ---
                
                ### Q: Как выбрать оптимальную топологию?
                
                **A:** Зависит от категории надёжности потребителей:
                
                | Категория | Допустимый перерыв | Рекомендуемая топология |
                |-----------|-------------------|-------------------------|
                | 1 | Не допускается | Двухлучевая |
                | 2 | До 1 часа | Кольцевая |
                | 3 | До 24 часов | Дерево (MST) |
                
                ---
                
                ### Q: Что такое ENS и почему это важно?
                
                **A:** ENS (Energy Not Supplied) — недоотпуск энергии в кВт·ч/год.
                
                **Интерпретация:**
                - ENS = 0 — идеальная надёжность
                - ENS < 1000 — высокая надёжность
                - ENS > 10000 — низкая надёжность
                
                **Формула:** `ENS = Σ(λ × L × t × S × cosφ)`
                
                где:
                - λ — интенсивность отказов (1/км·год)
                - L — длина участка (км)
                - t — время восстановления (ч)
                - S — мощность (кВА)
                
                ---
                
                ### Q: Как учесть послеаварийный режим?
                
                **A:** Поставьте галочку "Учитывать послеаварийный режим" в настройках.
                
                **Что происходит:**
                - Для кольцевой схемы: при отказе участка питание через другую сторону
                - Для двухлучевой: при отказе одного луча второй несёт полную нагрузку
                - Для деревьев: послеаварийный режим = нормальный (нет резерва)
                
                **Важно:** сечения выбираются по худшему режиму (нормальный или послеаварийный).
                
                ---
                
                ### Q: Как экспортировать результаты?
                
                **A:** Несколько способов:
                
                1. **Графики:** правый клик на графике → "Save image as..."
                2. **Таблицы:** скопируйте данные из таблиц
                3. **Скриншоты:** используйте `Win+Shift+S` для выделения области
                4. **Для отчёта:** используйте вкладку "🔬 Исследование" — там готовые графики
                
                ---
                
                ### Q: Можно ли изменить каталог кабелей?
                
                **A:** Да, отредактируйте файл `config.py`, список `CABLES`.
                
                **Формат:** `(сечение, I_доп, цена, r0, x0)`
                
                **Пример:**
                ```python
                CABLES = [
                    (35, 170, 900, 0.868, 0.100),
                    (50, 220, 1100, 0.607, 0.090),
                    # Добавьте свои кабели здесь
                ]
                ```
                """)
            
            # ===== РАЗДЕЛ 9: СОВЕТЫ =====
            with st.expander("🎓 9. Советы и рекомендации"):
                st.markdown("""
                ### Для студентов и дипломников
                
                1. **Начните с простого:**
                   - Сетка 15×15, 3-4 ТП, без препятствий
                   - Поймите, как работают разные топологии
                   - Затем усложняйте задачу
                
                2. **Делайте скриншоты:**
                   - Каждого значимого результата
                   - Для отчёта понадобятся графики и таблицы
                   - Используйте вкладку "🔬 Исследование" для серий экспериментов
                
                3. **Сравнивайте топологии:**
                   - Не выбирайте одну — покажите все 5
                   - Объясните, почему одна лучше другой
                   - Используйте фронт Парето для компромиссов
                
                4. **Проверяйте нормы:**
                   - ΔU ≤ 5% (ПУЭ)
                   - Загрузка кабелей ≤ 100%
                   - ENS в зависимости от категории надёжности
                
                5. **Экспериментируйте:**
                   - Меняйте число ТП (3→10)
                   - Добавляйте препятствия (0→30%)
                   - Смотрите, как меняются результаты
                
                ---
                
                ### Для инженеров-проектировщиков
                
                1. **Используйте реальные данные:**
                   - Замените каталог кабелей на актуальные цены
                   - Укажите реальные мощности ТП
                   - Задайте точные координаты (через масштаб)
                
                2. **Учитывайте категорию надёжности:**
                   - 1 категория → двухлучевая или кольцевая с АВР
                   - 2 категория → кольцевая
                   - 3 категория → MST или радиальная
                
                3. **Проверяйте послеаварийные режимы:**
                   - Включите "Учитывать послеаварийный режим"
                   - Проверьте загрузку кабелей в аварийном режиме
                   - Убедитесь, что ΔU не превышает норму
                
                4. **Оптимизируйте по TCO:**
                   - Не только капзатраты, но и потери + ENS
                   - Используйте вкладку "🔬 Исследование" → TCO
                   - Часто дешёвая схема дороже на горизонте 25 лет
                
                5. **Документируйте результаты:**
                   - Сохраняйте графики
                   - Экспортируйте таблицы
                   - Ведите журнал расчётов
                
                ---
                
                ### Для исследователей
                
                1. **Проводите масштабные эксперименты:**
                   - Используйте вкладку "🔬 Исследование"
                   - Увеличьте число сценариев (10-15)
                   - Анализируйте статистические закономерности
                
                2. **Изучайте чувствительность:**
                   - Как меняется ENS с ростом числа ТП?
                   - Как препятствия влияют на стоимость?
                   - Где находится оптимальный компромисс?
                
                3. **Сравнивайте с нормативами:**
                   - ПУЭ (правила устройства электроустановок)
                   - ГОСТ по надёжности
                   - Экономические нормативы
                
                4. **Визуализируйте результаты:**
                   - Радарная диаграмма для многокритериального анализа
                   - Фронт Парето для компромиссов
                   - Heatmap для сводной оценки
                
                5. **Делайте выводы:**
                   - Какие топологии оптимальны для разных условий?
                   - Как меняется картина с ростом сети?
                   - Где границы применимости каждой схемы?
                """)
            
            # ===== РАЗДЕЛ 10: ТЕХНИЧЕСКАЯ ИНФОРМАЦИЯ =====
            with st.expander("🔧 10. Техническая информация"):
                st.markdown("""
                ### Используемые алгоритмы
                
                1. **A* (A-star)** — поиск кратчайшего пути между точками
                   - Учитывает препятствия
                   - Эвристика: манхэттенское расстояние
                   - Сложность: O(n log n)
                
                2. **Прим (Prim's algorithm)** — построение минимального остовного дерева (MST)
                   - Жадный алгоритм
                   - Минимизирует суммарную длину
                   - Сложность: O(n²)
                
                3. **Жадный алгоритм** — построение магистрали
                   - На каждом шаге выбирается ближайшая ТП
                   - Формирует цепочку от источника
                
                4. **Расчёт потоков мощности** — для древовидных структур
                   - BFS для определения структуры дерева
                   - Накопление нагрузки от листьев к корню
                
                5. **Итеративная подгонка сечений** — по потере напряжения
                   - До 4 итераций увеличения сечений
                   - Проверяется ΔU для каждой ТП
                
                ---
                
                ### Структура проекта
                
                ```
                kl_research/
                ├── config.py          # Настройки и каталог кабелей
                ├── model.py           # Математическая модель
                ├── app.py             # Веб-интерфейс (Streamlit)
                ├── research.py        # Генерация графиков
                ├── main.py            # Базовый расчёт
                └── output/            # Результаты
                    ├── map.png
                    ├── exp1_bars.png
                    ├── fig01_topology_principles.png
                    └── ...
                ```
                
                ---
                
                ### Зависимости
                
                - **Python 3.8+**
                - **Streamlit** — веб-интерфейс
                - **Plotly** — интерактивные графики
                - **Matplotlib** — статические графики
                - **Pandas** — таблицы данных
                - **NumPy** — численные расчёты
                
                ---
                
                ### Установка
                
                ```bash
                # Создание виртуального окружения
                python -m venv .venv
                .venv\\Scripts\\activate  # Windows
                # или
                source .venv/bin/activate  # Linux/Mac
                
                # Установка зависимостей
                pip install streamlit plotly pandas matplotlib numpy
                ```
                
                ---
                
                ### Запуск
                
                ```bash
                # Веб-приложение
                streamlit run app.py
                
                # Генерация графиков
                python research.py
                
                # Базовый расчёт
                python main.py
                ```
                
                ---
                
                ### Лицензия и использование
                
                - Код открыт для учебных и исследовательских целей
                - При использовании в публикациях указывайте ссылку
                - Для коммерческого использования уточните параметры (цены, нормативы)
                
                ---
                
                ### Контакты и поддержка
                
                При возникновении вопросов:
                1. Проверьте раздел "Частые вопросы"
                2. Изучите примеры использования
                3. Попробуйте изменить параметры и посмотреть результаты
                
                Удачи в расчётах! 🚀
                """)

st.sidebar.markdown("---")
with st.sidebar.expander("ℹ️ О методике"):
    st.markdown("""
    **Алгоритмы:** A*, Прим (MST), жадный (магистраль)
    **Выбор сечения:** по Iдоп, ΔU, экономической плотности
    **Надёжность:** ENS = Σ(λ·L·t·S)
    """)