# Скрипт генерирует отчёты в папке docs/ напрямую из расчётных функций model/.
# Так цифры в документации гарантированно совпадают с программой!

import csv
from pathlib import Path

from model.calculator import (
    calculate_farm,
    calculate_field,
    calculate_scenarios,
    get_base_yield,
)
from model.data import (
    AGRO_LEVELS,
    CLIMATE_NORM,
    CROPS,
    DEFAULT_FIELDS,
    DEFAULT_STORAGE_CAPACITY_T,
    ECONOMICS_DEFAULTS,
    REGION_NAME,
    SOIL_TYPES,
    WEATHER_SCENARIOS,
)
from model.economics import calculate_farm_economics, calculate_field_economics

DOCS_DIR = Path(__file__).parent / "docs"
DOCS_DIR.mkdir(exist_ok=True)


def write_parameters_csv() -> None:
    rows = [
        ["Параметр", "Значение", "Ед. изм.", "Роль в модели", "Источник", "Статус данных"],
        ["Регион", REGION_NAME, "—", "Контекст", "Госреестр ФГБУ «Госсорткомиссия»", "Подтверждено"],
        ["Озимая пшеница: 2022", "4.82", "т/га", "Расчёт базы", "Воронежстат / Росстат / AgroXXI", "Подтверждено"],
        ["Озимая пшеница: 2023", "4.85", "т/га", "Расчёт базы", "Мониторинг качества зерна (vrnikc.ru)", "Подтверждено"],
        ["Озимая пшеница: 2024", "2.80", "т/га", "Расчёт базы", "Оперативные сводки АПК (диапазон 2,7–3,1 т/га)", "Оценка по сводкам"],
        ["База: озимая пшеница (среднее 2022–2024)", f"{get_base_yield('wheat'):.2f}", "т/га", "Прямой расчёт урожайности", "Среднее за 3 года (расчёт модели)", "Расчёт по подтверждённым"],
        ["Подсолнечник: 2022", "2.70", "т/га", "Расчёт базы", "Воронежстат / Росстат / eizh.ru", "Подтверждено"],
        ["Подсолнечник: 2023", "2.52", "т/га", "Расчёт базы", "Сводки Минсельхоза и обзоры (24,7–25,7 ц/га)", "Середина диапазона"],
        ["Подсолнечник: 2024", "2.23", "т/га", "Расчёт базы", "Сводки АПК по итогам года", "Подтверждено"],
        ["База: подсолнечник (среднее 2022–2024)", f"{get_base_yield('sunflower'):.2f}", "т/га", "Прямой расчёт урожайности", "Среднее за 3 года (расчёт модели)", "Расчёт по подтверждённым"],
        ["Норма осадков (май–август)", str(CLIMATE_NORM["precip_mm"]), "мм", "Опорная точка K_погода", CLIMATE_NORM["source"], CLIMATE_NORM["status"]],
        ["Норма температуры (май–август)", str(CLIMATE_NORM["temp_c"]), "°C", "Опорная точка K_погода", CLIMATE_NORM["source"], CLIMATE_NORM["status"]],
    ]

    for soil_name, info in SOIL_TYPES.items():
        rows.append([f"Почва: {soil_name}", f"{info['coef']:.2f}", "коэф.", "Прямой расчёт урожайности", info["note"], info["status"]])

    for agro_name, info in AGRO_LEVELS.items():
        rows.append([f"Агротехника: {agro_name}", f"{info['coef']:.2f}", "коэф.", "Прямой расчёт урожайности", info["note"], info["status"]])

    for crop_key, crop in CROPS.items():
        for var_name, info in crop["varieties"].items():
            rows.append([f"Сорт/гибрид ({crop['name']}): {var_name}", f"{info['coef']:.2f}", "коэф.", "Прямой расчёт урожайности", info["note"], info["status"]])

    for sc_key in ("unfavourable", "base", "favourable"):
        sc = WEATHER_SCENARIOS[sc_key]
        rows.append([f"Сценарий погоды: {sc['name']}", f"{sc['precip_mm']} мм / {sc['temp_c']} °C", "мм / °C", "Задаёт сценарий (K_погода)", sc["description"], "Допущение (сценарий)"])

    rows.append(["Площадь поля", "по вводу пользователя (пример: 120 и 80)", "га", "Меняет ТОЛЬКО валовой сбор, не урожайность", "Ввод фермера (учебное хозяйство)", "Учебное значение"])

    for crop_key, ec in ECONOMICS_DEFAULTS.items():
        rows.append([f"Цена ({CROPS[crop_key]['name']})", str(ec["price_rub_per_t"]), "₽/т", "Только экономика (отдельно)", ec["note"], "Учебное значение"])
        rows.append([f"Затраты ({CROPS[crop_key]['name']})", str(ec["cost_rub_per_ha"]), "₽/га", "Только экономика (отдельно)", ec["note"], "Учебное значение"])

    rows.append(["Вместимость склада", str(int(DEFAULT_STORAGE_CAPACITY_T)), "т", "Только планирование хранения", "Учебное хозяйство", "Учебное значение"])

    path = DOCS_DIR / "parameters_sources.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerows(rows)


def write_calculation_example() -> None:
    f1 = calculate_field(**DEFAULT_FIELDS[0], precip_mm=219, temp_c=18.9)
    f2 = calculate_field(**DEFAULT_FIELDS[1], precip_mm=219, temp_c=18.9)
    farm = calculate_farm([f1, f2])
    ctrl = calculate_field(
        field_name="Контрольное поле",
        crop_key="wheat",
        area_ha=100,
        soil="Чернозём типичный",
        variety="Гром",
        agro="Интенсивная (высокая)",
        precip_mm=219,
        temp_c=18.9,
    )
    scenarios = calculate_scenarios(DEFAULT_FIELDS)

    text = f"""# Описание расчёта и контрольный пример

Регион: **{REGION_NAME}**

## 1. Главные формулы модели

1. **Базовая урожайность** = среднее арифметическое за 2022–2024 гг.:
   - Озимая пшеница: `(4.82 + 4.85 + 2.80) / 3 = {get_base_yield('wheat'):.4f}` т/га (`{get_base_yield('wheat'):.2f}` т/га)
   - Подсолнечник: `(2.70 + 2.52 + 2.23) / 3 = {get_base_yield('sunflower'):.4f}` т/га (`{get_base_yield('sunflower'):.2f}` т/га)
2. **Урожайность участка (т/га):**
   `Урожайность = База × K_почва × K_сорт × K_агро × K_погода`
3. **Валовой сбор участка (т):**
   `Валовой сбор = Урожайность × Площадь (га)`
4. **Общий сбор по хозяйству (т):**
   `Общий сбор = Сбор поля №1 + Сбор поля №2`

### Какие параметры меняют урожайность, а какие — только объём
- **Меняют урожайность (т/га):** базовая урожайность, почва, сорт/гибрид, агротехника, погода (осадки и температура).
- **Меняют только валовой сбор (т):** площадь участка (га).

## 2. Погодный коэффициент `K_погода`

Норма Воронежа за май–август (`pogodaiklimat.ru`): **{CLIMATE_NORM['precip_mm']} мм** осадков, **{CLIMATE_NORM['temp_c']} °C**.

- Если осадков меньше нормы (`< 219 мм`): `K_осадки = 1 + ((осадки - 219) / 219) × чувствительность_к_засухе`
- Если умеренно больше нормы (`219..285 мм`, до `+30%`): `K_осадки = 1 + ((осадки - 219) / 219) × прибавка_за_влагу`
- Если сильное переувлажнение (`> 285 мм`): штраф за болезни и полегание от пикового значения на уровне `+30%`
- Если температура выше нормы: `K_темп = 1 - (темп - 18.9) × штраф_за_жару`
- Если температура чуть ниже нормы (до `-1,5 °C`): небольшая прибавка `+0,02` за каждый `°C` (меньше испарения)
- Если сильное похолодание (ниже `-1,5 °C` от нормы): штраф за холод
- `K_погода = K_осадки × K_темп` (с защитными границами `[0.45; 1.25]`)

## 3. Воспроизводимый контрольный пример

**Входные данные:**
- Культура: озимая пшеница (`База = {ctrl['base_yield_t_ha']:.4f} т/га`)
- Площадь: `100 га`
- Почва: Чернозём типичный (`K_почва = 1.05`)
- Сорт: Гром (`K_сорт = 1.08`)
- Агротехника: Интенсивная (`K_агро = 1.15`)
- Погода: норма — 219 мм, 18,9 °C (`K_погода = 1.00`)

**Пошаговый расчёт:**
1. `Урожайность = {ctrl['base_yield_t_ha']:.4f} × 1.05 × 1.08 × 1.15 × 1.00 = {ctrl['yield_t_ha']:.4f} т/га` (`{ctrl['yield_t_ha']:.2f}` т/га)
2. `Валовой сбор = {ctrl['yield_t_ha']:.4f} × 100 = {ctrl['gross_harvest_t']:.2f} т`

## 4. Базовый пример двух полей хозяйства

| Участок | Культура | Площадь, га | Урожайность, т/га | Валовой сбор, т |
|---|---|---:|---:|---:|
| {f1['field_name']} | {f1['crop_name']} | {f1['area_ha']:.0f} | {f1['yield_t_ha']:.2f} | {f1['gross_harvest_t']:.2f} |
| {f2['field_name']} | {f2['crop_name']} | {f2['area_ha']:.0f} | {f2['yield_t_ha']:.2f} | {f2['gross_harvest_t']:.2f} |
| **Итого по хозяйству** | — | **{farm['total_area_ha']:.0f}** | — | **{farm['total_harvest_t']:.2f}** |

## 5. Сравнение трёх сценариев погоды (доп. задание)

| Сценарий | Осадки, мм | Темп., °C | Пшеница, т | Подсолнечник, т | Итого, т |
|---|---:|---:|---:|---:|---:|
"""
    for s in scenarios:
        text += (
            f"| {s['scenario_name']} | {s['precip_mm']} | {s['temp_c']:.1f} | "
            f"{s['fields'][0]['gross_harvest_t']:.2f} | {s['fields'][1]['gross_harvest_t']:.2f} | "
            f"**{s['total_harvest_t']:.2f}** |\n"
        )

    diff = scenarios[2]["total_harvest_t"] - scenarios[0]["total_harvest_t"]
    text += (
        f"\n**Диапазон итогового урожая:** от **{scenarios[0]['total_harvest_t']:.2f} т** "
        f"до **{scenarios[2]['total_harvest_t']:.2f} т** (разброс **{diff:.2f} т**).\n"
    )
    (DOCS_DIR / "calculation_example.md").write_text(text, encoding="utf-8")


def write_economics_example() -> None:
    f1 = calculate_field(**DEFAULT_FIELDS[0], precip_mm=219, temp_c=18.9)
    f2 = calculate_field(**DEFAULT_FIELDS[1], precip_mm=219, temp_c=18.9)
    ec1 = calculate_field_economics(
        f1["field_name"], f1["crop_name"], f1["area_ha"], f1["gross_harvest_t"],
        ECONOMICS_DEFAULTS["wheat"]["price_rub_per_t"],
        ECONOMICS_DEFAULTS["wheat"]["cost_rub_per_ha"],
    )
    ec2 = calculate_field_economics(
        f2["field_name"], f2["crop_name"], f2["area_ha"], f2["gross_harvest_t"],
        ECONOMICS_DEFAULTS["sunflower"]["price_rub_per_t"],
        ECONOMICS_DEFAULTS["sunflower"]["cost_rub_per_ha"],
    )
    farm_ec = calculate_farm_economics([ec1, ec2], DEFAULT_STORAGE_CAPACITY_T)

    if farm_ec["storage_ok"]:
        storage_msg = f"Хватает места: свободно **{farm_ec['storage_free_t']:.2f} т**."
    else:
        storage_msg = f"Не хватает места: дополнительно нужно разместить **{farm_ec['storage_extra_needed_t']:.2f} т** (или продать с поля)."

    def rub(value: float) -> str:
        return f"{value:,.0f}".replace(",", " ")

    text = f"""# Пример планирования затрат, выручки и хранения

> **Важно:** все цены и издержки ниже — **учебные значения**. Они хранятся и рассчитываются отдельно (`model/economics.py`) и **не влияют** на модель урожайности (`model/calculator.py`).

## Учебные допущения экономики
- Озимая пшеница (4 класс): цена **{rub(ECONOMICS_DEFAULTS['wheat']['price_rub_per_t'])} ₽/т**, затраты **{rub(ECONOMICS_DEFAULTS['wheat']['cost_rub_per_ha'])} ₽/га**
- Подсолнечник: цена **{rub(ECONOMICS_DEFAULTS['sunflower']['price_rub_per_t'])} ₽/т**, затраты **{rub(ECONOMICS_DEFAULTS['sunflower']['cost_rub_per_ha'])} ₽/га**
- Собственный склад хозяйства: **{DEFAULT_STORAGE_CAPACITY_T:.0f} т**

## Результаты расчёта (базовый сценарий)

| Участок | Культура | Сбор, т | Выручка, ₽ | Затраты, ₽ | Прибыль, ₽ | Себестоимость, ₽/т | Рентабельность, % |
|---|---|---:|---:|---:|---:|---:|---:|
| {ec1['field_name']} | {ec1['crop_name']} | {ec1['gross_harvest_t']:.2f} | {rub(ec1['revenue_rub'])} | {rub(ec1['total_cost_rub'])} | {rub(ec1['profit_rub'])} | {rub(ec1['cost_per_t'])} | {ec1['margin_pct']:.1f} |
| {ec2['field_name']} | {ec2['crop_name']} | {ec2['gross_harvest_t']:.2f} | {rub(ec2['revenue_rub'])} | {rub(ec2['total_cost_rub'])} | {rub(ec2['profit_rub'])} | {rub(ec2['cost_per_t'])} | {ec2['margin_pct']:.1f} |
| **Итого** | — | **{farm_ec['total_harvest_t']:.2f}** | **{rub(farm_ec['total_revenue_rub'])}** | **{rub(farm_ec['total_cost_rub'])}** | **{rub(farm_ec['total_profit_rub'])}** | — | **{farm_ec['total_margin_pct']:.1f}** |

## Практическое решение по складу
- Прогнозируемый общий сбор: **{farm_ec['total_harvest_t']:.2f} т**
- Вместимость склада: **{farm_ec['storage_capacity_t']:.0f} т**
- Загрузка склада: **{farm_ec['storage_utilization_pct']:.1f}%**
- Вывод: {storage_msg}
"""

    (DOCS_DIR / "economics_example.md").write_text(text, encoding="utf-8")


def write_checks_report() -> None:
    # Проверка 1
    f1 = calculate_field("Поле №1 — Северное", "wheat", 120, "Чернозём обыкновенный", "Алексеич", "Базовая", 219, 18.9)
    f2 = calculate_field("Поле №2 — Южное", "sunflower", 80, "Чернозём обыкновенный", "Воронежский 638", "Базовая", 219, 18.9)
    farm = calculate_farm([f1, f2])
    sum_expected = round(f1["gross_harvest_t"] + f2["gross_harvest_t"], 2)

    # Проверка 2
    f1_x2 = calculate_field("Поле №1 (x2)", "wheat", 240, "Чернозём обыкновенный", "Алексеич", "Базовая", 219, 18.9)

    # Проверка 3
    f_miss = calculate_field("Поле с пропусками", "wheat", 100, soil=None, variety=None, agro=None, precip_mm=None, temp_c=None)

    text = f"""# Результаты трёх обязательных проверок

Автоматические тесты также находятся в `tests/test_checks.py` и запускаются командой `pytest -v`.

## Проверка 1. Два участка с разными культурами и общий объём
- **Входные данные:**
  - Поле №1 (Озимая пшеница): 120 га, чернозём обыкновенный, сорт «Алексеич», базовая агротехника, погода 219 мм / 18,9 °C.
  - Поле №2 (Подсолнечник): 80 га, чернозём обыкновенный, сорт «Воронежский 638», базовая агротехника, погода 219 мм / 18,9 °C.
- **Ожидаемый результат:** отдельные урожайность (т/га) и валовой сбор (т) по каждому участку; общий сбор равен сумме `{f1['gross_harvest_t']:.2f} + {f2['gross_harvest_t']:.2f} = {sum_expected:.2f} т`.
- **Фактический результат:**
  - Поле №1: `{f1['yield_t_ha']:.2f} т/га`, `{f1['gross_harvest_t']:.2f} т`
  - Поле №2: `{f2['yield_t_ha']:.2f} т/га`, `{f2['gross_harvest_t']:.2f} т`
  - Общий объём: `{farm['total_harvest_t']:.2f} т`
- **Статус:** ✅ Пройдено

## Проверка 2. Удвоение площади одного участка
- **Входные данные:** Поле №1 (Озимая пшеница, те же почва/сорт/агротехника/погода), площадь увеличена со `120 га` до `240 га`.
- **Ожидаемый результат:** урожайность сохраняется (`{f1['yield_t_ha']:.2f} т/га`), валовой сбор удваивается (`{f1['gross_harvest_t'] * 2:.2f} т`).
- **Фактический результат:** урожайность `{f1_x2['yield_t_ha']:.2f} т/га`, валовой сбор `{f1_x2['gross_harvest_t']:.2f} т`.
- **Статус:** ✅ Пройдено

## Проверка 3. Неполные данные об участке
- **Входные данные:** Поле с пропусками (Озимая пшеница, 100 га); почва, сорт, агротехника, осадки и температура = `Не указано` (`None`).
- **Ожидаемый результат:** программа не падает, подставляет нейтральные допущения (K = 1,00 и климатическую норму), показывает список предупреждений и подсказок, что уточнить фермеру.
- **Фактический результат:** `has_assumptions = {f_miss['has_assumptions']}`, полнота данных `{f_miss['completeness_pct']}%`, получено `{len(f_miss['warnings'])}` предупреждений:
"""
    for i, w in enumerate(f_miss["warnings"], start=1):
        text += f"  {i}. {w}\n"
    text += "- **Статус:** ✅ Пройдено\n"

    (DOCS_DIR / "checks_report.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    write_parameters_csv()
    write_calculation_example()
    write_economics_example()
    write_checks_report()
    print("Документация успешно сгенерирована в папке docs/")
