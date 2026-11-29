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
    """Упрощённый A* с гарантированной работой"""
    if start == goal:
        return [start]
    
    # Открытый список: (f_score, counter, node)
    # counter нужен для того, чтобы heapq не сравнивал узлы при одинаковых f
    counter = 0
    open_set = [(0.0, counter, start)]
    counter += 1
    
    # Словари для отслеживания пути и стоимости
    came_from = {start: None}
    g_score = {start: 0}
    
    while open_set:
        f, _, current = heapq.heappop(open_set)
        
        # Если текущий узел - цель, восстанавливаем путь
        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = came_from[current]
            return path[::-1]
        
        # Пропускаем, если уже нашли лучший путь
        if f > g_score.get(current, float('inf')) + abs(current[0] - goal[0]) + abs(current[1] - goal[1]):
            continue
        
        # Проверяем соседей
        for neighbor in grid.neighbors(current):
            tentative_g = g_score[current] + 1
            
            # Если нашли лучший путь к соседу
            if tentative_g < g_score.get(neighbor, float('inf')):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                
                # Вычисляем эвристику (манхэттенское расстояние)
                h = abs(neighbor[0] - goal[0]) + abs(neighbor[1] - goal[1])
                f_score = tentative_g + h
                
                heapq.heappush(open_set, (f_score, counter, neighbor))
                counter += 1
    
    return None

# Тесты
print("Тест 1: пустое поле 5x5")
grid1 = Grid(5, 5, [])
path1 = astar(grid1, (0, 0), (4, 4))
print(f"  Путь: {path1}")
print(f"  Длина: {len(path1) - 1 if path1 else 'НЕТ'}")

print("\nТест 2: поле с препятствием")
grid2 = Grid(5, 5, [(2, 2)])
path2 = astar(grid2, (0, 0), (4, 4))
print(f"  Путь: {path2}")
print(f"  Длина: {len(path2) - 1 if path2 else 'НЕТ'}")

print("\nТест 3: непроходимая стена")
grid3 = Grid(5, 5, [(2, 0), (2, 1), (2, 2), (2, 3), (2, 4)])
path3 = astar(grid3, (0, 0), (4, 4))
print(f"  Путь: {path3}")
print(f"  Длина: {len(path3) - 1 if path3 else 'НЕТ ПУТИ'}")

print("\nГотово!")