from config import Config
from model import run, TOPO_NAMES

print("=" * 80)
print("РЕЗУЛЬТАТЫ СРАВНЕНИЯ ТОПОЛОГИЙ")
print("=" * 80)
print()
print(f"{'Топология':<20} {'Капзатраты':>12} {'Длина':>10} {'ENS':>12} {'max ΔU':>10}")
print(f"{'':<20} {'(тыс.руб)':>12} {'(км)':>10} {'(кВт·ч)':>12} {'(%)':>10}")
print("-" * 80)

results = []
for topo_key in ["radial", "double", "trunk", "mst", "ring"]:
    cfg = Config(topology=topo_key)
    result = run(cfg)
    if result:
        results.append({
            'name': TOPO_NAMES[topo_key],
            'capex': result['capex'],
            'length': result['length'],
            'ens': result['ens'],
            'max_du': result['max_du'],
            'reliab': result['reliab']
        })

for r in results:
    print(f"{r['name']:<20} {r['capex']:>12.0f} {r['length']:>10.1f} {r['ens']:>12.0f} {r['max_du']:>10.2f}")

print()
print("=" * 80)
print("АНАЛИЗ РЕЗУЛЬТАТОВ")
print("=" * 80)

# Находим лучшую топологию по каждому критерию
best_capex = min(results, key=lambda x: x['capex'])
best_length = min(results, key=lambda x: x['length'])
best_ens = min(results, key=lambda x: x['ens'])
best_du = min(results, key=lambda x: x['max_du'])
best_reliab = max(results, key=lambda x: x['reliab'])

print(f"✓ Минимальные капзатраты: {best_capex['name']} ({best_capex['capex']:.0f} тыс.руб)")
print(f"✓ Минимальная длина: {best_length['name']} ({best_length['length']:.1f} км)")
print(f"✓ Минимальный ENS (лучшая надёжность): {best_ens['name']} ({best_ens['ens']:.0f} кВт·ч)")
print(f"✓ Минимальное ΔU: {best_du['name']} ({best_du['max_du']:.2f}%)")
print(f"✓ Максимальная надёжность: {best_reliab['name']} ({best_reliab['reliab']*100:.4f}%)")

print()
print("ВЫВОДЫ:")
print("-" * 80)

# Проверяем, какие топологии лидируют
winners = {}
for key, val in [('capex', best_capex), ('length', best_length), ('ens', best_ens)]:
    winners[val['name']] = winners.get(val['name'], 0) + 1

for name, count in sorted(winners.items(), key=lambda x: x[1], reverse=True):
    print(f"• {name}: лидирует по {count} критериям")

print()
print("Откройте файл output/exp1_bars.png для визуализации")