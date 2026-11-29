"""Поле -> граф -> трассы (A*) -> топология -> потоки -> выбор КЛ -> метрики."""
import heapq, math, itertools
from config import CABLES, Config

class Grid:
    def __init__(self, w, h, obstacles):
        self.w, self.h = w, h
        self.obs = set(map(tuple, obstacles))
    def free(self, r, c):
        return 0 <= r < self.h and 0 <= c < self.w and (r, c) not in self.obs
    def neighbors(self, rc):
        r, c = rc
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if self.free(r + dr, c + dc):
                yield (r + dr, c + dc)

def astar(grid, start, goal):
    if start == goal:
        return [start]
    
    counter = 0
    open_set = [(0.0, counter, start)]
    counter += 1
    
    came_from = {start: None}
    g_score = {start: 0}
    
    while open_set:
        f, _, current = heapq.heappop(open_set)
        
        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = came_from[current]
            return path[::-1]
        
        if f > g_score.get(current, float('inf')) + abs(current[0] - goal[0]) + abs(current[1] - goal[1]):
            continue
        
        for neighbor in grid.neighbors(current):
            tentative_g = g_score[current] + 1
            
            if tentative_g < g_score.get(neighbor, float('inf')):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                
                h = abs(neighbor[0] - goal[0]) + abs(neighbor[1] - goal[1])
                f_score = tentative_g + h
                
                heapq.heappush(open_set, (f_score, counter, neighbor))
                counter += 1
    
    return None

def _seg(u, v, path, **kw):
    d = {"u": u, "v": v, "path": path}; d.update(kw); return d

def topo_radial(grid, points, P):
    return [_seg(0, i, P[(0, i)]) for i in range(1, len(points))]

def topo_double(grid, points, P):
    edges = []
    for i in range(1, len(points)):
        p1 = astar(grid, points[0], points[i])
        block = set(p1[1:-1])
        grid.obs |= block
        p2 = astar(grid, points[0], points[i])
        grid.obs -= block
        edges.append(_seg(0, i, p1, tp=i))
        if p2:
            edges.append(_seg(0, i, p2, tp=i))
    return edges

def topo_trunk(grid, points, P):
    edges, rest, cur = [], set(range(1, len(points))), 0
    while rest:
        j = min(rest, key=lambda j: len(P[(cur, j)]))
        edges.append(_seg(cur, j, P[(cur, j)]))
        cur = j
        rest.discard(j)
    return edges

def topo_mst(grid, points, P):
    n = len(points)
    in_t, edges = {0}, []
    while len(in_t) < n:
        best = None
        for i in in_t:
            for j in range(n):
                if j not in in_t and (i, j) in P:
                    w = len(P[(i, j)]) - 1
                    if best is None or w < best[0]:
                        best = (w, i, j)
        if best is None:
            break
        _, i, j = best
        in_t.add(j)
        edges.append(_seg(i, j, P[(i, j)]))
    return edges

def topo_ring(grid, points, P):
    e = topo_trunk(grid, points, P)
    last = e[-1]["v"]
    e.append(_seg(last, 0, P[(last, 0)]))
    return e

TOPO = {
    "radial": topo_radial,
    "double": topo_double,
    "trunk": topo_trunk,
    "mst": topo_mst,
    "ring": topo_ring
}
TOPO_NAMES = {
    "radial": "радиальная",
    "double": "двухлучевая",
    "trunk": "магистральная",
    "mst": "дерево (MST)",
    "ring": "кольцевая"
}

def tree_flows(edges, loads, n):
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
    return flow, parent

def ring_flows(edges, loads, n, cell_km):
    m = len(edges)
    L = [(len(e["path"]) - 1) * cell_km for e in edges]
    cyc = [e["u"] for e in edges]
    S = [loads.get(v, 0.0) for v in cyc]
    Ltot = sum(L)
    suffix = [0.0] * (m + 1)
    for k in range(m - 1, -1, -1):
        suffix[k] = suffix[k + 1] + L[k]
    f = sum(S[k] * suffix[k] / Ltot for k in range(1, m))
    fn = [0.0] * m
    for k in range(m):
        fn[k] = f
        if k + 1 <= m - 1:
            f -= S[k + 1]
    fp = [0.0] * m
    for bad in range(m):
        acc = 0.0
        for k in range(bad - 1, -1, -1):
            acc += S[k + 1]
            fp[k] = max(fp[k], acc)
        acc = 0.0
        for k in range(bad + 1, m):
            if k <= m - 1:
                acc += S[k]
                fp[k] = max(fp[k], acc)
    return fn, fp

def cab(sec):
    return next(c for c in CABLES if c[0] == sec)

def next_sec(sec):
    i = next(i for i, c in enumerate(CABLES) if c[0] == sec)
    return CABLES[min(i + 1, len(CABLES) - 1)][0]

def pick_sec(I, cfg):
    sec = CABLES[-1][0]
    for s, ia, p, r0, x0 in CABLES:
        if ia >= I:
            sec = s
            break
    if cfg.econ:
        s_ec = CABLES[-1][0]
        for s, ia, p, r0, x0 in CABLES:
            if s >= I / cfg.j_ec:
                s_ec = s
                break
        sec = max(sec, s_ec)
    return sec

def du_seg(S_kVA, L_km, sec, cfg):
    """Потеря напряжения на участке, %"""
    r0, x0 = cab(sec)[3], cab(sec)[4]
    sin = math.sqrt(1 - cfg.cos_phi**2)
    # Упрощённая формула: ΔU% = (P*R + Q*X) / (10 * U²)
    return S_kVA * L_km * (r0 * cfg.cos_phi + x0 * sin) / (cfg.U_nom**2 * 10)

def run(cfg: Config):
    grid = Grid(cfg.W, cfg.H, cfg.obstacles)
    points = [tuple(cfg.source)] + [tuple(t[:2]) for t in cfg.tps]
    n = len(points)
    loads = {0: 0.0}
    for i, t in enumerate(cfg.tps, 1):
        loads[i] = float(t[2])
    P = {}
    for i, j in itertools.combinations(range(n), 2):
        p = astar(grid, points[i], points[j])
        if p is None:
            return None
        P[(i, j)] = P[(j, i)] = p
    edges = TOPO[cfg.topology](grid, points, P)
    m = len(edges)
    L = [(len(e["path"]) - 1) * cfg.cell_km for e in edges]

    # Расчёт потоков мощности для разных топологий
    if cfg.topology == "ring":
        fn, fp = ring_flows(edges, loads, n, cfg.cell_km)
        cyc = [e["u"] for e in edges]
        chains = {i: list(range(cyc.index(i))) for i in range(1, n)}
    elif cfg.topology == "double":
        fn, fp, chains = [], [], {}
        for k, e in enumerate(edges):
            s = loads[e["tp"]]
            fn.append(s / 2)  # Нормальный режим: половина нагрузки
            fp.append(s)      # Послеаварийный: полная нагрузка
            chains.setdefault(e["tp"], []).append(k)
        for i in chains:
            chains[i] = chains[i][:1]  # Для ΔU берём первый луч
    else:
        fn, parent = tree_flows(edges, loads, n)
        # Для деревьев послеаварийный режим = нормальный (нет резервирования)
        fp = list(fn)
        chains = {}
        for i in range(1, n):
            ch, v = [], i
            while v:
                p, k = parent[v]
                ch.append(k)
                v = p
            chains[i] = ch

    # Шаг 1: Выбор сечений по допустимому току (учитываем худший режим)
    secs = []
    for k in range(m):
        I_max = max(fn[k], fp[k] if cfg.reserve_check else fn[k])
        I_line = I_max / (math.sqrt(3) * cfg.U_nom)
        secs.append(pick_sec(I_line, cfg))

    # Шаг 2: Проверка и подгонка по ΔU (итеративно)
    def du_of_chain(ch):
        """Суммарная потеря напряжения по цепи до ТП"""
        return sum(du_seg(abs(fn[k]), L[k], secs[k], cfg) for k in ch)
    
    du_values = {i: du_of_chain(ch) for i, ch in chains.items()}
    
    # Итеративная подгонка: увеличиваем сечения на участках с максимальным ΔU
    max_iterations = 10
    for iteration in range(max_iterations):
        max_du_tpi = max(du_values.items(), key=lambda x: x[1])
        if max_du_tpi[1] <= cfg.du_limit:
            break
        
        # Находим проблемную цепь и увеличиваем сечения на её участках
        problem_chain = max_du_tpi[0]
        for k in chains[problem_chain]:
            secs[k] = next_sec(secs[k])
        
        # Пересчитываем ΔU
        du_values = {i: du_of_chain(ch) for i, ch in chains.items()}

    du = {i: du_of_chain(ch) for i, ch in chains.items()}

    # Шаг 3: Экономические и надёжностные расчёты
    capex = sum((cab(s)[2] + cfg.trench_price) * l for s, l in zip(secs, L))
    cos = cfg.cos_phi
    
    if cfg.topology == "ring":
        ens = sum(cfg.lambda_km * l * cfg.t_switch * abs(f) * cos for l, f in zip(L, fn))
    elif cfg.topology == "double":
        ens = 0.0
        by = {}
        for k, e in enumerate(edges):
            by.setdefault(e["tp"], []).append(k)
        for i, ks in by.items():
            u = [cfg.lambda_km * L[k] * cfg.t_repair / 8760 for k in ks]
            ens += loads[i] * cos * 8760 * (u[0] * (u[1] if len(u) > 1 else 0.0))
    else:
        ens = sum(cfg.lambda_km * l * cfg.t_repair * f * cos for l, f in zip(L, fn))
    
    p_sum = sum(loads.values()) * cos
    
    # Добавляем детальную информацию о выборе сечений
    cable_details = []
    for k in range(m):
        I_normal = fn[k] / (math.sqrt(3) * cfg.U_nom) if fn[k] > 0 else 0
        I_emergency = fp[k] / (math.sqrt(3) * cfg.U_nom) if fp[k] > 0 else 0
        I_allow = cab(secs[k])[1]
        loading_normal = (I_normal / I_allow * 100) if I_allow > 0 else 0
        loading_emergency = (I_emergency / I_allow * 100) if I_allow > 0 else 0
        
        cable_details.append({
            "edge_idx": k,
            "sec_mm2": secs[k],
            "I_allow_A": I_allow,
            "I_normal_A": I_normal,
            "I_emergency_A": I_emergency,
            "loading_normal_pct": loading_normal,
            "loading_emergency_pct": loading_emergency,
            "length_km": L[k]
        })
    
    return {
        "edges": edges,
        "secs": secs,
        "du": du,
        "capex": capex,
        "length": sum(L),
        "ens": ens,
        "max_du": max(du.values()),
        "reliab": 1 - ens / (p_sum * 8760) if p_sum else 1.0,
        "points": points,
        "loads": loads,
        "cable_details": cable_details,
        "flows_normal": fn,
        "flows_emergency": fp
    }