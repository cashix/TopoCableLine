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
obstacle_mode = st.sidebar.radio("Режим препятствий", 
                                  ["Нет", "Случайные", "Заданный квадрат"], 0)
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
    
    available_cells = [(r, c) for r in range(H) for c in range(W) 
                       if (r, c) not in occupied and (r, c) not in buffer_cells]
    
    if available_cells and n_obs > 0:
        np.random.seed(42)
        n_obs = min(n_obs, len(available_cells))
        chosen = np.random.choice(len(available_cells), n_obs, replace=False)
        obstacles = [available_cells[i] for i in chosen]

elif obstacle_mode == "Заданный квадрат":
    obs_size = st.sidebar.slider("Размер квадрата", 2, min(W, H)//2, 4)
    obs_x = st.sidebar.slider("X левого верхнего угла", 0, W-obs_size, W//2 - obs_size//2)
    obs_y = st.sidebar.slider("Y левого верхнего угла", 0, H-obs_size, H//2 - obs_size//2)
    raw_obstacles = [(r, c) for r in range(obs_y, obs_y+obs_size) 
                     for c in range(obs_x, obs_x+obs_size)]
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
            cfg = Config(
                W=W, H=H, cell_km=cell_km, obstacles=obstacles,
                source=source, tps=tps_data, topology=topo,
                reserve_check=reserve_check, du_limit=du_limit,
                cos_phi=cos_phi, econ=econ, lambda_km=lambda_km,
                t_repair=t_repair, t_switch=t_switch, trench_price=trench_price
            )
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
        st.session_state.config = Config(W=W, H=H, cell_km=cell_km, obstacles=obstacles,
                                         source=source, tps=tps_data)

# ============================================
# ФУНКЦИИ ДЛЯ ИССЛЕДОВАТЕЛЬСКОЙ ЧАСТИ
# ============================================
def random_cfg(seed, n_tp, p_obs, W_val=20, H_val=20, topology="mst"):
    """Генерирует случайную конфигурацию сети для исследований"""
    rnd = random.Random(seed)
    cells = [(r, c) for r in range(H_val) for c in range(W_val)]
    rnd.shuffle(cells)
    k = int(p_obs * W_val * H_val)
    k = min(k, len(cells) - n_tp - 1)
    source_rnd = cells[k]
    tps_rnd = [(r, c, rnd.choice([250, 400, 630])) for r, c in cells[k+1:k+1+n_tp]]
    return Config(
        W=W_val, H=H_val, cell_km=0.5,
        obstacles=cells[:k], source=source_rnd, tps=tps_rnd,
        topology=topology,  # <-- ТЕПЕРЬ ПЕРЕДАЁМ ТОПОЛОГИЮ
        reserve_check=True, du_limit=5.0, cos_phi=0.92,
        U_nom=10.0, econ=False, j_ec=1.0,
        lambda_km=0.05, t_repair=24.0, t_switch=1.0,
        trench_price=1000.0
    )

@st.cache_data(show_spinner=False)
@st.cache_data(show_spinner=False)
def run_research_experiment(n_tps_list, densities_list, n_seeds):
    TOPS = ("radial", "double", "trunk", "mst", "ring")
    
    scaling_data = {t: {"n": [], "capex": [], "length": [], "ens": [], "reliab": []}
                    for t in TOPS}
    
    for n_tp in n_tps_list:
        for t in TOPS:
            caps, lens, enss, rels = [], [], [], []
            for seed in range(n_seeds):
                r = run(random_cfg(seed, n_tp, 0.15, topology=t))  # <-- ПЕРЕДАЁМ topology=t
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
    
    sensitivity_data = {t: {"density": [], "capex": [], "length": []}
                        for t in TOPS}
    
    for p in densities_list:
        for t in TOPS:
            caps, lens = [], []
            for seed in range(n_seeds):
                r = run(random_cfg(seed, 6, p, topology=t))  # <-- ПЕРЕДАЁМ topology=t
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
            r = run(random_cfg(seed, 6, 0.15, topology=t))  # <-- ПЕРЕДАЁМ topology=t
            if r:
                pareto_data.append({
                    "topo": t,
                    "capex": r["capex"],
                    "reliab": r["reliab"] * 100,
                    "ens": r["ens"]
                })
    
    tco_data = []
    energy_price_local = 5.0
    years = 25
    load_factor = 0.3
    
    for t in TOPS:
        cfg = Config(topology=t)  # <-- Здесь уже правильно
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
            
            tco_data.append({
                "topo": t,
                "capex": capex_val,
                "loss_cost": loss_cost,
                "ens_cost": ens_cost,
                "total": capex_val + loss_cost + ens_cost
            })
    
    return {
        "scaling": scaling_data,
        "sensitivity": sensitivity_data,
        "pareto": pareto_data,
        "tco": tco_data
    }

# ============================================
# ОТОБРАЖЕНИЕ РЕЗУЛЬТАТОВ
# ============================================
if "last_results" in st.session_state:
    results = st.session_state.last_results
    errors = st.session_state.get("errors", {})
    cfg = st.session_state.config
    
    valid_results = {k: v for k, v in results.items() if v is not None}
    
    if not valid_results:
        st.error("❌ Не удалось построить ни одну из топологий!")
        st.markdown("### Возможные причины:")
        st.markdown("- Препятствия блокируют пути между источником и ТП")
        st.markdown("- Координаты попадают на препятствия")
        if errors:
            st.markdown("### Детали ошибок:")
            for topo, err in errors.items():
                st.markdown(f"- **{TOPO_NAMES[topo]}:** {err}")
    else:
        # Создаём вкладки
        tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
            ["🗺️ Карта", "📊 Сравнение", "⚡ Электрика", 
             "📋 Детали", "📈 Графики", "🔬 Исследование"]
        )
        
        # ============================================
        # ВКЛАДКА 1: КАРТА ТРАСС
        # ============================================
        with tab1:
            st.subheader("Визуализация трасс")
            valid_topos = [t for t in results.keys() if results[t] is not None]
            selected_topo = st.selectbox("Топология", valid_topos,
                                         format_func=lambda x: TOPO_NAMES[x])
            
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
                    ax.plot(x_coords, y_coords, "-o", ms=4, lw=2.5, 
                           color=color, alpha=0.8)
                    
                    mid = e["path"][len(e["path"]) // 2]
                    ax.annotate(f"{r['secs'][idx]} мм²", 
                               (mid[1] + 0.6, mid[0] + 0.4),
                               fontsize=9, color="darkred", fontweight="bold",
                               bbox=dict(boxstyle="round,pad=0.3", 
                                        facecolor="lightyellow", alpha=0.9))
                
                for i, (rr, cc) in enumerate(r["points"]):
                    if i == 0:
                        ax.plot(cc + 0.5, rr + 0.5, "s", ms=18, color="gold", 
                               markeredgecolor="black", markeredgewidth=2)
                        ax.annotate("ИП", (cc + 0.5, rr + 0.5), fontsize=11, 
                                   ha="center", va="center", fontweight="bold")
                    else:
                        ax.plot(cc + 0.5, rr + 0.5, "s", ms=15, color="red",
                               markeredgecolor="darkred", markeredgewidth=1.5)
                        ax.annotate(f"ТП{i}", (cc + 0.5, rr + 0.5), fontsize=9, 
                                   ha="center", va="bottom", xytext=(0, 5),
                                   textcoords="offset points", fontweight="bold")
                
                ax.set_xlim(0, cfg.W)
                ax.set_ylim(cfg.H, 0)
                ax.set_xticks(range(cfg.W + 1))
                ax.set_yticks(range(cfg.H + 1))
                ax.grid(alpha=0.3)
                ax.set_title(f"{TOPO_NAMES[selected_topo]}", fontsize=14, fontweight="bold")
                st.pyplot(fig)
        
        # ============================================
        # ВКЛАДКА 2: СРАВНЕНИЕ ТОПОЛОГИЙ
        # ============================================
        with tab2:
            st.subheader("Сравнение топологий")
            
            df_data = []
            for topo, r in valid_results.items():
                df_data.append({
                    "Топология": TOPO_NAMES[topo],
                    "Длина (км)": round(r["length"], 1),
                    "Капзатраты (тыс.руб)": int(r["capex"]),
                    "ENS (кВт·ч/год)": round(r["ens"], 1),
                    "Макс. ΔU (%)": round(r["max_du"], 2),
                    "Надёжность": f"{r['reliab']*100:.4f}%"
                })
            
            df = pd.DataFrame(df_data)
            st.dataframe(df, use_container_width=True, hide_index=True)
            
            col1, col2 = st.columns(2)
            with col1:
                fig1 = px.bar(df, x="Топология", y="Капзатраты (тыс.руб)",
                             title="Капитальные затраты", color="Капзатраты (тыс.руб)",
                             color_continuous_scale="RdYlGn_r")
                st.plotly_chart(fig1, use_container_width=True)
            with col2:
                fig2 = px.bar(df, x="Топология", y="ENS (кВт·ч/год)",
                             title="Недоотпуск энергии", color="ENS (кВт·ч/год)",
                             color_continuous_scale="Reds")
                st.plotly_chart(fig2, use_container_width=True)
        
        # ============================================
        # ВКЛАДКА 3: ЭЛЕКТРИЧЕСКИЕ ПАРАМЕТРЫ
        # ============================================
        with tab3:
            st.subheader("⚡ Электрические параметры")
            
            elec_topo = st.selectbox("Топология для анализа", valid_topos,
                                     format_func=lambda x: TOPO_NAMES[x], key="elec")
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
                    edge_flows = []
                    for e in r["edges"]:
                        edge_flows.append(r['loads'].get(e["v"], 0))
                
                elif elec_topo in ["trunk", "mst"]:
                    edge_flows = calculate_tree_flows(r["edges"], r['loads'], len(r["points"]))
                
                elif elec_topo == "ring":
                    m = len(r["edges"])
                    cyc = [e["u"] for e in r["edges"]]
                    edge_flows = [r['loads'].get(cyc[(k+1) % m], 0) / 2 for k in range(m)]
                
                elif elec_topo == "double":
                    edge_flows = []
                    for e in r["edges"]:
                        edge_flows.append(r['loads'].get(e.get("tp", e["v"]), 0) / 2)
                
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
                    Z = math.sqrt(R**2 + X**2)
                    
                    sin_phi = math.sqrt(1 - cos_phi**2)
                    dU_kV = math.sqrt(3) * I_line * (R * cos_phi + X * sin_phi) / 1000
                    dU_percent = (dU_kV / U_nom) * 100
                    
                    P_loss_kW = 3 * I_line**2 * R / 1000
                    total_power_loss += P_loss_kW
                    
                    Q_loss_kVAr = 3 * I_line**2 * X / 1000
                    total_reactive_power += Q_loss_kVAr
                    
                    loading_percent = (I_line / I_allow) * 100 if I_allow > 0 else 0
                    
                    edges_elec.append({
                        "Участок": f"{e['u']} → {e['v']}",
                        "Длина (км)": round(length, 2),
                        "Сечение (мм²)": sec,
                        "Мощность (кВА)": round(flow_power, 1),
                        "Ток (А)": round(I_line, 1),
                        "I доп (А)": I_allow,
                        "Загрузка (%)": round(loading_percent, 1),
                        "ΔU (%)": round(dU_percent, 2),
                        "R (Ом)": round(R, 3),
                        "X (Ом)": round(X, 3),
                        "ΔP (кВт)": round(P_loss_kW, 2),
                        "ΔQ (кВАр)": round(Q_loss_kVAr, 2)
                    })
                
                st.markdown("#### Параметры участков")
                edges_df = pd.DataFrame(edges_elec)
                st.dataframe(edges_df, use_container_width=True, hide_index=True)
                
                st.markdown("#### Сводные показатели")
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    st.metric("Общая мощность", f"{total_apparent_power:.0f} кВА")
                with col2:
                    loss_percent = (total_power_loss / total_apparent_power * 100) if total_apparent_power > 0 else 0
                    st.metric("Суммарные потери P", f"{total_power_loss:.2f} кВт",
                             delta=f"{loss_percent:.2f}%",
                             delta_color="inverse")
                with col3:
                    st.metric("Суммарные потери Q", f"{total_reactive_power:.2f} кВАр")
                with col4:
                    avg_loading = sum(e["Загрузка (%)"] for e in edges_elec) / len(edges_elec) if edges_elec else 0
                    st.metric("Средняя загрузка", f"{avg_loading:.1f} %")
                
                st.markdown("#### Визуализация параметров")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    fig_current = px.bar(edges_df, x="Участок", y="Ток (А)",
                                        title="Распределение токов по участкам",
                                        color="Загрузка (%)",
                                        color_continuous_scale="RdYlGn")
                    if len(edges_df) > 0:
                        max_i_allow = edges_df["I доп (А)"].max()
                        fig_current.add_hline(y=max_i_allow, 
                                             line_dash="dash", line_color="red",
                                             annotation_text="I допустимый")
                    st.plotly_chart(fig_current, use_container_width=True)
                
                with col2:
                    fig_loss = px.bar(edges_df, x="Участок", y="ΔP (кВт)",
                                     title="Потери активной мощности",
                                     color="ΔP (кВт)",
                                     color_continuous_scale="Oranges")
                    st.plotly_chart(fig_loss, use_container_width=True)
                
                st.markdown("#### Экономика потерь")
                hours_per_year = 8760
                load_factor = 0.3
                annual_loss_kWh = total_power_loss * hours_per_year * load_factor
                annual_loss_cost = annual_loss_kWh * energy_price
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Годовые потери энергии", f"{annual_loss_kWh:.0f} кВт·ч")
                with col2:
                    st.metric("Стоимость потерь в год", f"{annual_loss_cost:.0f} руб")
                with col3:
                    st.metric("Стоимость потерь за 10 лет", f"{annual_loss_cost*10:.0f} руб")
                
                if loss_percent < 3:
                    st.success(f"✓ Потери мощности {loss_percent:.2f}% — отлично")
                elif loss_percent < 5:
                    st.info(f"ℹ Потери мощности {loss_percent:.2f}% — нормально")
                else:
                    st.warning(f"⚠ Потери мощности {loss_percent:.2f}% — велики")
                
                st.markdown("#### Особенности топологии")
                if elec_topo == "radial":
                    st.info("**Радиальная схема:** каждая ТП питается отдельной линией от источника.")
                elif elec_topo == "trunk":
                    st.info("**Магистральная схема:** нагрузка накапливается вдоль магистрали.")
                elif elec_topo == "mst":
                    st.info("**Дерево (MST):** оптимальная древовидная структура.")
                elif elec_topo == "ring":
                    st.info("**Кольцевая схема:** нагрузка делится между двумя направлениями.")
                elif elec_topo == "double":
                    st.info("**Двухлучевая схема:** каждая ТП имеет два независимых луча питания.")
        
        # ============================================
        # ВКЛАДКА 4: ДЕТАЛЬНЫЙ ОТЧЁТ
        # ============================================
        with tab4:
            st.subheader("📋 Детальный отчёт")
            
            detail_topo = st.selectbox("Топология", valid_topos,
                                       format_func=lambda x: TOPO_NAMES[x], key="detail")
            r = results[detail_topo]
            
            if r:
                st.markdown(f"### {TOPO_NAMES[detail_topo]} топология")
                
                col1, col2, col3 = st.columns(3)
                col1.markdown(f"**Длина сети:** {r['length']:.2f} км")
                col2.markdown(f"**Участков:** {len(r['edges'])}")
                col3.markdown(f"**Мощность:** {sum(r['loads'].values()):.0f} кВА")
                
                st.markdown("### Потребители")
                consumers_data = []
                for i, t in enumerate(cfg.tps, 1):
                    consumers_data.append({
                        "ТП": f"ТП{i}",
                        "Координаты": f"({t[1]}, {t[0]})",
                        "Мощность (кВА)": t[2]
                    })
                consumers_df = pd.DataFrame(consumers_data)
                st.dataframe(consumers_df, use_container_width=True, hide_index=True)
                
                st.markdown("### Оценка решения")
                crit_col1, crit_col2 = st.columns(2)
                
                with crit_col1:
                    if r["max_du"] <= du_limit:
                        st.success(f"✓ ΔU {r['max_du']:.2f}% ≤ {du_limit}%")
                    else:
                        st.error(f"✗ ΔU {r['max_du']:.2f}% > {du_limit}%")
                    
                    if r["reliab"] > 0.999:
                        st.success(f"✓ Надёжность: {r['reliab']*100:.4f}%")
                    else:
                        st.warning(f"⚠ Надёжность: {r['reliab']*100:.4f}%")
                
                with crit_col2:
                    avg_cost = r["capex"] / r["length"] if r["length"] > 0 else 0
                    st.info(f"Средняя стоимость: {avg_cost:.0f} тыс.руб/км")
                    total_load = sum(r['loads'].values())
                    if total_load > 0:
                        st.info(f"ENS: {r['ens']/total_load:.2f} кВт·ч/кВА")
        
        # ============================================
        # ВКЛАДКА 5: ГРАФИКИ
        # ============================================
        with tab5:
            st.subheader("📈 Графики для анализа")
            
            if len(valid_results) >= 2:
                radar_data = []
                max_length = max([r["length"] for r in valid_results.values()])
                max_capex = max([r["capex"] for r in valid_results.values()])
                max_ens = max([r["ens"] for r in valid_results.values()])
                
                for topo, r in valid_results.items():
                    radar_data.append({
                        "Топология": TOPO_NAMES[topo],
                        "Длина": r["length"] / max_length if max_length > 0 else 0,
                        "Капзатраты": r["capex"] / max_capex if max_capex > 0 else 0,
                        "ENS": r["ens"] / max_ens if max_ens > 0 else 0,
                        "Надёжность": r["reliab"]
                    })
                
                fig = go.Figure()
                for data in radar_data:
                    fig.add_trace(go.Scatterpolar(
                        r=[data["Длина"], data["Капзатраты"], data["ENS"], 
                           data["Надёжность"], data["Длина"]],
                        theta=["Длина", "Капзатраты", "ENS", "Надёжность", "Длина"],
                        fill='toself', name=data["Топология"], opacity=0.6))
                
                fig.update_layout(
                    polar=dict(radialaxis=dict(visible=True, range=[0, 1])),
                    title="Многокритериальное сравнение")
                st.plotly_chart(fig, use_container_width=True)
                
                scatter_data = []
                for topo, r in valid_results.items():
                    scatter_data.append({
                        "Топология": TOPO_NAMES[topo],
                        "Капзатраты (тыс.руб)": r["capex"],
                        "Надёжность (%)": r["reliab"] * 100,
                        "ENS": r["ens"]
                    })
                
                scatter_df = pd.DataFrame(scatter_data)
                fig_scatter = px.scatter(scatter_df, x="Капзатраты (тыс.руб)", 
                                         y="Надёжность (%)",
                                         size="ENS", color="Топология",
                                         title="Фронт Парето: Стоимость vs Надёжность")
                st.plotly_chart(fig_scatter, use_container_width=True)
        
        # ============================================
        # ВКЛАДКА 6: ИССЛЕДОВАТЕЛЬСКАЯ ЧАСТЬ
        # ============================================
        with tab6:
            st.subheader("🔬 Исследовательские эксперименты")
            st.markdown("Масштабные исследования для анализа закономерностей")
            
            st.markdown("### ⚙️ Параметры исследования")
            
            col1, col2, col3 = st.columns(3)
            with col1:
                n_tps_range = st.slider("Диапазон числа ТП", 3, 10, (3, 8), 
                                        help="Мин. и макс. число ТП для анализа")
            with col2:
                n_seeds = st.slider("Количество случайных сценариев", 3, 15, 5,
                                    help="Больше = точнее, но медленнее")
            with col3:
                max_density = st.slider("Макс. плотность препятствий (%)", 5, 30, 20,
                                        help="Верхняя граница исследования")
            
            n_tps_list = list(range(n_tps_range[0], n_tps_range[1] + 1))
            densities_list = [p / 100 for p in range(0, max_density + 1, 5)]
            
            run_research = st.button("🚀 Запустить исследование", type="primary",
                                     use_container_width=True)
            
            if run_research:
                total_runs = (len(n_tps_list) * 5 + len(densities_list) * 5) * n_seeds + n_seeds * 10
                st.info(f"Будет выполнено ~{total_runs} расчётов. Это займёт 1-3 минуты.")
                
                with st.spinner("Выполняется серия расчётов..."):
                    research_results = run_research_experiment(
                        tuple(n_tps_list), tuple(densities_list), n_seeds
                    )
                    st.session_state.research_results = research_results
            
            if "research_results" in st.session_state:
                res = st.session_state.research_results
                
                # ===== БЛОК 1: Масштабирование =====
                st.markdown("---")
                st.markdown("### 📈 Эксперимент 1: Масштабирование по числу ТП")
                st.markdown("Как меняются ключевые показатели с ростом сети")
                
                scaling = res["scaling"]
                valid_topos_s = [t for t in scaling if scaling[t]["n"]]
                
                if valid_topos_s:
                    fig_capex = go.Figure()
                    for t in valid_topos_s:
                        fig_capex.add_trace(go.Scatter(
                            x=scaling[t]["n"], y=scaling[t]["capex"],
                            mode='lines+markers', name=TOPO_NAMES[t],
                            line=dict(width=2.5), marker=dict(size=8)
                        ))
                    fig_capex.update_layout(
                        title="Капитальные затраты vs число ТП",
                        xaxis_title="Количество ТП",
                        yaxis_title="Капзатраты, тыс.руб",
                        hovermode='x unified'
                    )
                    
                    fig_ens = go.Figure()
                    for t in valid_topos_s:
                        fig_ens.add_trace(go.Scatter(
                            x=scaling[t]["n"], y=scaling[t]["ens"],
                            mode='lines+markers', name=TOPO_NAMES[t],
                            line=dict(width=2.5), marker=dict(size=8)
                        ))
                    fig_ens.update_layout(
                        title="Недоотпуск энергии vs число ТП",
                        xaxis_title="Количество ТП",
                        yaxis_title="ENS, кВт·ч/год",
                        hovermode='x unified'
                    )
                    
                    col1, col2 = st.columns(2)
                    col1.plotly_chart(fig_capex, use_container_width=True)
                    col2.plotly_chart(fig_ens, use_container_width=True)
                    
                    st.markdown("**Ключевые выводы:**")
                    avg_capex = {t: sum(scaling[t]["capex"]) / len(scaling[t]["capex"]) 
                                 for t in valid_topos_s}
                    avg_ens = {t: sum(scaling[t]["ens"]) / len(scaling[t]["ens"]) 
                               for t in valid_topos_s}
                    
                    best_capex = min(avg_capex.items(), key=lambda x: x[1])
                    best_ens = min(avg_ens.items(), key=lambda x: x[1])
                    
                    st.markdown(f"- 🏆 **Минимальные капзатраты:** {TOPO_NAMES[best_capex[0]]}")
                    st.markdown(f"- 🏆 **Минимальный ENS (макс. надёжность):** {TOPO_NAMES[best_ens[0]]}")
                
                # ===== БЛОК 2: Чувствительность к препятствиям =====
                st.markdown("---")
                st.markdown("### 🏗️ Эксперимент 2: Чувствительность к плотности застройки")
                st.markdown("Как препятствия (здания, инфраструктура) влияют на стоимость")
                
                sensitivity = res["sensitivity"]
                valid_topos_sens = [t for t in sensitivity if sensitivity[t]["density"]]
                
                if valid_topos_sens:
                    fig_sens = go.Figure()
                    for t in valid_topos_sens:
                        fig_sens.add_trace(go.Scatter(
                            x=sensitivity[t]["density"], y=sensitivity[t]["capex"],
                            mode='lines+markers', name=TOPO_NAMES[t],
                            line=dict(width=2.5), marker=dict(size=8)
                        ))
                    fig_sens.update_layout(
                        title="Влияние плотности препятствий на капзатраты",
                        xaxis_title="Плотность препятствий, %",
                        yaxis_title="Капзатраты, тыс.руб",
                        hovermode='x unified'
                    )
                    st.plotly_chart(fig_sens, use_container_width=True)
                    
                    st.markdown("**Рост капзатратов при увеличении плотности с 0% до максимум:**")
                    sens_table = []
                    for t in valid_topos_sens:
                        base = sensitivity[t]["capex"][0]
                        max_val = sensitivity[t]["capex"][-1]
                        growth = ((max_val - base) / base * 100) if base > 0 else 0
                        sens_table.append({
                            "Топология": TOPO_NAMES[t],
                            "Базовые затраты (тыс.руб)": int(base),
                            "При макс. препятствиях": int(max_val),
                            "Рост (%)": f"{growth:.1f}%"
                        })
                    st.dataframe(pd.DataFrame(sens_table), use_container_width=True, hide_index=True)
                
                # ===== БЛОК 3: Фронт Парето =====
                st.markdown("---")
                st.markdown("### ⚖️ Эксперимент 3: Компромисс «Стоимость — Надёжность»")
                st.markdown("Фронт Парето показывает оптимальные решения")
                
                pareto = res["pareto"]
                if pareto:
                    pareto_df = pd.DataFrame(pareto)
                    
                    fig_pareto = px.scatter(
                        pareto_df, x="capex", y="reliab",
                        color="topo",
                        labels={
                            "capex": "Капзатраты, тыс.руб",
                            "reliab": "Надёжность, %",
                            "topo": "Топология"
                        },
                        hover_data={"ens": True, "topo": True}
                    )
                    
                    fig_pareto.update_layout(
                        title="Фронт Парето",
                        hovermode='closest',
                        legend_title_text="Топология"
                    )
                    st.plotly_chart(fig_pareto, use_container_width=True)
                    
                    st.markdown("**Анализ фронта Парето:**")
                    for t_key, t_name in TOPO_NAMES.items():
                        subset = [p for p in pareto if p["topo"] == t_key]
                        if subset:
                            avg_capex_p = sum(p["capex"] for p in subset) / len(subset)
                            avg_rel = sum(p["reliab"] for p in subset) / len(subset)
                            st.markdown(f"- **{t_name}**: средние капзатраты {avg_capex_p:.0f} тыс.руб, "
                                       f"надёжность {avg_rel:.4f}%")
                
                # ===== БЛОК 4: TCO =====
                st.markdown("---")
                st.markdown("### 💰 Эксперимент 4: Полная стоимость жизненного цикла (TCO)")
                st.markdown("Капзатраты + потери энергии + ущерб от ENS за 25 лет")
                
                tco = res["tco"]
                if tco:
                    tco_df = pd.DataFrame(tco)
                    
                    fig_tco = go.Figure()
                    
                    fig_tco.add_trace(go.Bar(
                        x=[TOPO_NAMES[t] for t in tco_df["topo"]],
                        y=tco_df["capex"],
                        name="Капитальные затраты",
                        marker_color="#2ECC71"
                    ))
                    fig_tco.add_trace(go.Bar(
                        x=[TOPO_NAMES[t] for t in tco_df["topo"]],
                        y=tco_df["loss_cost"],
                        name="Потери энергии (25 лет)",
                        marker_color="#F39C12"
                    ))
                    fig_tco.add_trace(go.Bar(
                        x=[TOPO_NAMES[t] for t in tco_df["topo"]],
                        y=tco_df["ens_cost"],
                        name="Ущерб от ENS (25 лет)",
                        marker_color="#E74C3C"
                    ))
                    
                    fig_tco.update_layout(
                        title="Структура полной стоимости (25 лет)",
                        barmode='stack',
                        xaxis_title="Топология",
                        yaxis_title="Стоимость, тыс.руб",
                        legend=dict(orientation="h", yanchor="bottom", y=1.02)
                    )
                    
                    for i, row in enumerate(tco_df.itertuples()):
                        fig_tco.add_annotation(
                            x=TOPO_NAMES[row.topo],
                            y=row.total + 3000,
                            text=f"{row.total:.0f}",
                            showarrow=False,
                            font=dict(size=11, color="black", family="Arial Black")
                        )
                    
                    st.plotly_chart(fig_tco, use_container_width=True)
                    
                    st.markdown("**Сводная таблица TCO:**")
                    tco_table = []
                    for row in tco_df.itertuples():
                        tco_table.append({
                            "Топология": TOPO_NAMES[row.topo],
                            "Капзатраты (тыс.руб)": int(row.capex),
                            "Потери (тыс.руб)": int(row.loss_cost),
                            "ENS (тыс.руб)": int(row.ens_cost),
                            "ИТОГО (тыс.руб)": int(row.total)
                        })
                    st.dataframe(pd.DataFrame(tco_table), use_container_width=True, hide_index=True)
                    
                    best_tco = tco_df.loc[tco_df["total"].idxmin()]
                    st.success(f"🏆 **Оптимальный выбор по TCO:** {TOPO_NAMES[best_tco.topo]} "
                              f"(полная стоимость {best_tco.total:.0f} тыс.руб за 25 лет)")
                
                # ===== ИТОГОВЫЕ ВЫВОДЫ =====
                st.markdown("---")
                st.markdown("### 📋 Итоговые выводы исследования")
                
                with st.expander("📖 Развернуть выводы", expanded=True):
                    st.markdown("""
                    **1. По капитальным затратам:**
                    - Дерево (MST) и магистральная схемы дают минимальные капзатраты
                    - Двухлучевая схема в 2-3 раза дороже из-за дублирования линий
                    
                    **2. По надёжности (ENS):**
                    - Кольцевая и двухлучевая схемы обеспечивают минимальный недоотпуск
                    - Радиальная схема имеет самый высокий ENS
                    
                    **3. По чувствительности к препятствиям:**
                    - Магистральная схема наиболее уязвима к препятствиям
                    - Кольцевая схема лучше адаптируется к сложной застройке
                    
                    **4. По компромиссу стоимость/надёжность:**
                    - Кольцевая схема часто находится на фронте Парето
                    - Для 3 категории надёжности — дерево (MST)
                    - Для 1 категории — двухлучевая или кольцевая
                    
                    **5. По полной стоимости (TCO):**
                    - Нужно учитывать не только капзатраты, но и потери + ущерб от ENS
                    - Часто дешёвая по капзатратам схема оказывается дороже на горизонте 25 лет
                    """)

st.sidebar.markdown("---")
with st.sidebar.expander("ℹ️ О методике"):
    st.markdown("""
    **Алгоритмы:** A*, Прим (MST), жадный (магистраль)
    
    **Выбор сечения:** по Iдоп, ΔU, экономической плотности
    
    **Надёжность:** ENS = Σ(λ·L·t·S)
    
    **Электрика:** токи, потери, загрузка
    """)