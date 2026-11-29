"""
Экспорт данных для анализа
Запуск: python export_data.py
"""
from config import Config, CABLES
from model import run, TOPO_NAMES, cab

def print_section(title):
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)

def export_all_data():
    print_section("КОНФИГУРАЦИЯ РАСЧЁТА")
    
    cfg = Config()
    print(f"Размер сетки: {cfg.W} x {cfg.H}")
    print(f"Масштаб клетки: {cfg.cell_km} км")
    print(f"Источник питания: координаты {cfg.source}")
    print(f"Количество ТП: {len(cfg.tps)}")
    
    print("\nТрансформаторные подстанции:")
    for i, tp in enumerate(cfg.tps, 1):
        print(f"  ТП{i}: координаты ({tp[0]}, {tp[1]}), мощность {tp[2]} кВА")
    
    print(f"\nПрепятствия: {len(cfg.obstacles)} клеток")
    print(f"Предел ΔU: {cfg.du_limit}%")
    print(f"cos φ: {cfg.cos_phi}")
    print(f"Напряжение: {cfg.U_nom} кВ")
    print(f"Учитывать послеаварийный режим: {cfg.reserve_check}")
    print(f"Стоимость прокладки: {cfg.trench_price} тыс.руб/км")
    
    print_section("СРАВНЕНИЕ ТОПОЛОГИЙ")
    
    # Заголовок таблицы
    print(f"{'Топология':<20} {'Капзатраты':>12} {'Длина':>10} {'ENS':>12} {'max ΔU':>10} {'Надёжность':>12}")
    print(f"{'':-<20} {'(тыс.руб)':>12} {'(км)':>10} {'(кВт·ч/год)':>12} {'(%)':>10} {'(%)':>12}")
    print("-" * 80)
    
    results = {}
    for topo_key in ["radial", "double", "trunk", "mst", "ring"]:
        cfg_topo = Config(topology=topo_key)
        result = run(cfg_topo)
        if result:
            results[topo_key] = result
            print(f"{TOPO_NAMES[topo_key]:<20} "
                  f"{result['capex']:>12.0f} "
                  f"{result['length']:>10.1f} "
                  f"{result['ens']:>12.0f} "
                  f"{result['max_du']:>10.2f} "
                  f"{result['reliab']*100:>12.4f}")
    
    print_section("ДЕТАЛЬНАЯ ИНФОРМАЦИЯ ПО ТОПОЛОГИЯМ")
    
    for topo_key, result in results.items():
        print(f"\n{'#' * 80}")
        print(f"  {TOPO_NAMES[topo_key].upper()}")
        print(f"{'#' * 80}")
        
        print(f"\nОбщие показатели:")
        print(f"  Длина сети: {result['length']:.2f} км")
        print(f"  Капзатраты: {result['capex']:.0f} тыс.руб")
        print(f"  Недоотпуск энергии: {result['ens']:.0f} кВт·ч/год")
        print(f"  Максимальная потеря напряжения: {result['max_du']:.2f}%")
        print(f"  Коэффициент надёжности: {result['reliab']*100:.4f}%")
        
        print(f"\nПараметры участков ({len(result['edges'])} шт.):")
        print(f"  {'№':>3} {'Участок':>15} {'Длина(км)':>10} {'Сечение':>10} {'I норм(А)':>10} {'I авар(А)':>10} {'Загрузка(%)':>12}")
        print(f"  {'-':>3} {'-':>15} {'-':>10} {'(мм²)':>10} {'-':>10} {'-':>10} {'-':>12}")
        
        for i, (edge, detail) in enumerate(zip(result['edges'], result['cable_details']), 1):
            length = (len(edge["path"]) - 1) * cfg.cell_km
            print(f"  {i:>3} {str(edge['u'])+'->'+str(edge['v']):>15} "
                  f"{length:>10.2f} "
                  f"{detail['sec_mm2']:>10} "
                  f"{detail['I_normal_A']:>10.1f} "
                  f"{detail['I_emergency_A']:>10.1f} "
                  f"{detail['loading_normal_pct']:>12.1f}")
        
        print(f"\nПотери напряжения до каждой ТП:")
        for tp_idx, du_val in result['du'].items():
            print(f"  ТП{tp_idx}: {du_val:.2f}%")
    
    print_section("АНАЛИЗ РЕЗУЛЬТАТОВ")
    
    if results:
        best_capex = min(results.items(), key=lambda x: x[1]['capex'])
        best_length = min(results.items(), key=lambda x: x[1]['length'])
        best_ens = min(results.items(), key=lambda x: x[1]['ens'])
        best_du = min(results.items(), key=lambda x: x[1]['max_du'])
        best_reliab = max(results.items(), key=lambda x: x[1]['reliab'])
        
        print(f"Лучшие показатели по критериям:")
        print(f"  Минимальные капзатраты: {TOPO_NAMES[best_capex[0]]} ({best_capex[1]['capex']:.0f} тыс.руб)")
        print(f"  Минимальная длина: {TOPO_NAMES[best_length[0]]} ({best_length[1]['length']:.1f} км)")
        print(f"  Минимальный ENS: {TOPO_NAMES[best_ens[0]]} ({best_ens[1]['ens']:.0f} кВт·ч/год)")
        print(f"  Минимальное ΔU: {TOPO_NAMES[best_du[0]]} ({best_du[1]['max_du']:.2f}%)")
        print(f"  Максимальная надёжность: {TOPO_NAMES[best_reliab[0]]} ({best_reliab[1]['reliab']*100:.4f}%)")
    
    print_section("КАТАЛОГ КАБЕЛЕЙ")
    print(f"  {'Сечение(мм²)':>12} {'Iдоп(А)':>10} {'Цена(тыс.руб/км)':>18} {'r0(Ом/км)':>12} {'x0(Ом/км)':>12}")
    print(f"  {'-':>12} {'-':>10} {'-':>18} {'-':>12} {'-':>12}")
    for sec, i_allow, price, r0, x0 in CABLES:
        print(f"  {sec:>12} {i_allow:>10} {price:>18} {r0:>12.3f} {x0:>12.3f}")
    
    print_section("КОНЕЦ ОТЧЁТА")

if __name__ == "__main__":
    export_all_data()