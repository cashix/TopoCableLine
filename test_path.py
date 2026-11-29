import heapq
import math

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
    
    g = {start: 0.0}
    came = {start: None}
    q = [(0.0, start)]
    
    while q:
        f, cur = heapq.heappop(q)
        
        if cur == goal:
            path = []
            while cur is not None:
                path.append(cur)
                cur = came[cur]
            return path[::-1]
        
        if f > g.get(cur, math.inf):
            continue
        
        for nb in grid.neighbors(cur):
            ng = g[cur] + 1.0
            if ng < g.get(nb, math.inf):
                g[nb] = ng
                came[nb] = cur
                heapq.heappush(q, (ng + abs(nb[0] - goal[0]) + abs(nb[1] - goal[1]), nb))
    
    return None

# Тест 1: пустое поле
print("Тест 1: пустое поле 5x5")
grid1 = Grid(5, 5, [])
path1 = astar(grid1, (0, 0), (4, 4))
print(f"  Путь от (0,0) до (4,4): {path1}")
print(f"  Длина: {len(path1) - 1 if path1 else 'НЕТ'}")

# Тест 2: с препятствием
print("\nТест 2: поле с препятствием в центре")
grid2 = Grid(5, 5, [(2, 2)])
path2 = astar(grid2, (0, 0), (4, 4))
print(f"  Путь от (0,0) до (4,4): {path2}")
print(f"  Длина: {len(path2) - 1 if path2 else 'НЕТ'}")

# Тест 3: непроходимое препятствие
print("\nТест 3: стена блокирует путь")
grid3 = Grid(5, 5, [(2, 0), (2, 1), (2, 2), (2, 3), (2, 4)])
path3 = astar(grid3, (0, 0), (4, 4))
print(f"  Путь от (0,0) до (4,4): {path3}")
print(f"  Длина: {len(path3) - 1 if path3 else 'НЕТ ПУТИ'}")

print("\nВсе тесты завершены")