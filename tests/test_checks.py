# Автотесты: три обязательные проверки кейса + контрольный пример + сценарии + экономика.
# Запуск: pytest -v

import sys
from pathlib import Path

# Добавляем корень проекта в путь поиска модулей, чтобы работал и `pytest`, и `python -m pytest`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from model.calculator import (
    assess_weather_risk,
    calculate_farm,
    calculate_field,
    calculate_scenarios,
    explain_yield_factors,
    get_base_yield,
)
from model.economics import (
    calculate_farm_economics,
    calculate_field_economics,
    compare_sell_vs_store,
    evaluate_financial_stress_test,
)
import pytest


def test_check_1_two_fields_and_total():
    """Проверка 1: два участка с разными культурами — видны отдельные результаты и общий объём."""
    field1 = calculate_field(
        field_name="Поле №1 — Северное",
        crop_key="wheat",
        area_ha=120,
        soil="Чернозём обыкновенный",
        variety="Алексеич",
        agro="Базовая",
        precip_mm=219,
        temp_c=18.9,
    )
    field2 = calculate_field(
        field_name="Поле №2 — Южное",
        crop_key="sunflower",
        area_ha=80,
        soil="Чернозём обыкновенный",
        variety="Воронежский 638",
        agro="Базовая",
        precip_mm=219,
        temp_c=18.9,
    )
    farm = calculate_farm([field1, field2])

    assert field1["crop_name"] == "Озимая пшеница"
    assert field2["crop_name"] == "Подсолнечник"
    assert field1["gross_harvest_t"] > 0
    assert field2["gross_harvest_t"] > 0
    assert abs(farm["total_harvest_t"] - (field1["gross_harvest_t"] + field2["gross_harvest_t"])) < 0.01
    assert farm["total_area_ha"] == 200.0


def test_check_2_double_area_keeps_yield_doubles_harvest():
    """Проверка 2: при удвоении площади урожайность сохраняется, а валовой сбор удваивается."""
    # Проверяем как базовые условия (как в отчёте checks_report.md), так и усиленные
    cases = [
        ("Чернозём обыкновенный", "Алексеич", "Базовая", 219, 18.9),
        ("Чернозём типичный", "Гром", "Интенсивная (высокая)", 240, 19.2),
    ]
    for soil, variety, agro, precip_mm, temp_c in cases:
        base = calculate_field(
            field_name="Поле №1",
            crop_key="wheat",
            area_ha=120,
            soil=soil,
            variety=variety,
            agro=agro,
            precip_mm=precip_mm,
            temp_c=temp_c,
        )
        doubled = calculate_field(
            field_name="Поле №1 (удвоенная площадь)",
            crop_key="wheat",
            area_ha=240,
            soil=soil,
            variety=variety,
            agro=agro,
            precip_mm=precip_mm,
            temp_c=temp_c,
        )

        assert doubled["yield_t_ha"] == base["yield_t_ha"]
        assert abs(doubled["gross_harvest_t"] - base["gross_harvest_t"] * 2) < 0.02


def test_check_3_missing_data_shows_assumptions():
    """Проверка 3: если часть или все необязательные данные отсутствуют, видны допущения и предупреждения."""
    # Полное отсутствие необязательных факторов (5 из 5)
    incomplete = calculate_field(
        field_name="Поле с неполными данными",
        crop_key="wheat",
        area_ha=100,
        soil=None,
        variety=None,
        agro=None,
        precip_mm=None,
        temp_c=None,
    )

    assert incomplete["has_assumptions"] is True
    assert len(incomplete["warnings"]) == 5
    assert incomplete["completeness_pct"] == 0
    assert incomplete["yield_t_ha"] == round(get_base_yield("wheat"), 4)

    # Частичное отсутствие данных (не указаны почва и агротехника — 2 из 5, как в отчёте и на слайде 6)
    partial = calculate_field(
        field_name="Поле №1 — Северное",
        crop_key="wheat",
        area_ha=120,
        soil=None,
        variety="Алексеич",
        agro=None,
        precip_mm=219,
        temp_c=18.9,
    )
    assert partial["has_assumptions"] is True
    assert len(partial["warnings"]) == 2
    assert partial["completeness_pct"] == 60


def test_control_example_reproducible():
    """Контрольный пример воспроизводится вручную по формуле (и при норме, и при отклонении погоды)."""
    # 1. Контрольный пример при норме погоды (K_погода = 1.00)
    # База пшеницы = (4.82 + 4.85 + 2.80) / 3 = 4.156666... т/га
    # Чернозём типичный (1.05) * Гром (1.08) * Интенсивная (1.15) * Норма погоды (1.00)
    expected_base = (4.82 + 4.85 + 2.80) / 3
    expected_yield = expected_base * 1.05 * 1.08 * 1.15 * 1.00
    expected_harvest = expected_yield * 100

    result = calculate_field(
        field_name="Контрольное поле",
        crop_key="wheat",
        area_ha=100,
        soil="Чернозём типичный",
        variety="Гром",
        agro="Интенсивная (высокая)",
        precip_mm=219,
        temp_c=18.9,
    )

    assert abs(result["yield_t_ha"] - expected_yield) < 0.001
    assert abs(result["gross_harvest_t"] - expected_harvest) < 0.05

    # 2. Проверка воспроизводимости погодного коэффициента (неблагоприятный сценарий: 153 мм, 21.4 °C)
    k_precip = 1.0 + ((153 - 219) / 219) * 0.90
    k_temp = 1.0 - (21.4 - 18.9) * 0.04
    expected_k_weather = k_precip * k_temp
    unfav_wheat = calculate_field(
        field_name="Поле №1 — Северное",
        crop_key="wheat",
        area_ha=120,
        soil="Чернозём обыкновенный",
        variety="Алексеич",
        agro="Базовая",
        precip_mm=153,
        temp_c=21.4,
    )
    assert abs(unfav_wheat["k_weather"] - expected_k_weather) < 0.001
    assert abs(unfav_wheat["gross_harvest_t"] - (expected_base * expected_k_weather * 120)) < 0.05


def test_scenarios_ordering():
    """Неблагоприятный сценарий < Базовый < Благоприятный."""
    fields = [
        {"field_name": "Поле №1", "crop_key": "wheat", "area_ha": 120, "soil": "Чернозём обыкновенный", "variety": "Алексеич", "agro": "Базовая"},
        {"field_name": "Поле №2", "crop_key": "sunflower", "area_ha": 80, "soil": "Чернозём обыкновенный", "variety": "Воронежский 638", "agro": "Базовая"},
    ]
    scenarios = calculate_scenarios(fields)
    unfav, base, fav = [s["total_harvest_t"] for s in scenarios]
    assert unfav < base < fav


def test_economics_and_storage_separate():
    """Отдельный модуль экономики правильно считает прибыль, нехватку склада и не зависит от модели урожайности."""
    # Проверяем архитектурную изоляцию: economics.py не импортирует calculator.py
    econ_src = (Path(__file__).resolve().parent.parent / "model" / "economics.py").read_text(encoding="utf-8")
    assert "calculator" not in econ_src

    f1 = calculate_field_economics("Поле №1", "Озимая пшеница", 120, 500, 12000, 32000)
    f2 = calculate_field_economics("Поле №2", "Подсолнечник", 80, 200, 30000, 28000)
    farm_econ = calculate_farm_economics([f1, f2], storage_capacity_t=650)

    assert f1["revenue_rub"] == 6_000_000
    assert f1["total_cost_rub"] == 3_840_000
    assert f1["profit_rub"] == 2_160_000
    assert farm_econ["storage_ok"] is False
    assert farm_econ["storage_extra_needed_t"] == 50.0


def test_explain_yield_factors_exact_reconciliation():
    """Сумма delta_harvest_t по шагам 1–5 точно совпадает с gross_harvest_t."""
    cases = [
        # Базовое поле №1 (пшеница, норма)
        dict(
            field_name="Поле №1 — Северное",
            crop_key="wheat",
            area_ha=120,
            soil="Чернозём обыкновенный",
            variety="Алексеич",
            agro="Базовая",
            precip_mm=219,
            temp_c=18.9,
        ),
        # Базовое поле №2 (подсолнечник, норма)
        dict(
            field_name="Поле №2 — Южное",
            crop_key="sunflower",
            area_ha=80,
            soil="Чернозём обыкновенный",
            variety="Воронежский 638",
            agro="Базовая",
            precip_mm=219,
            temp_c=18.9,
        ),
        # Контрольный пример (542.07 т)
        dict(
            field_name="Контрольное поле",
            crop_key="wheat",
            area_ha=100,
            soil="Чернозём типичный",
            variety="Гром",
            agro="Интенсивная (высокая)",
            precip_mm=219,
            temp_c=18.9,
        ),
        # Засуха (неблагоприятный сценарий)
        dict(
            field_name="Поле №1 — засуха",
            crop_key="wheat",
            area_ha=120,
            soil="Тёмно-серая лесная",
            variety="Гром",
            agro="Интенсивная (высокая)",
            precip_mm=153,
            temp_c=21.4,
        ),
    ]
    for kwargs in cases:
        res = calculate_field(**kwargs)
        steps = explain_yield_factors(res)

        assert len(steps) == 6
        assert [s["step"] for s in steps] == [
            "База региона",
            "Почва",
            "Сорт / гибрид",
            "Агротехника",
            "Погода",
            "Итого сбор",
        ]
        assert steps[0]["measure"] == "absolute"
        assert steps[0]["coef"] == 1.0
        assert all(s["measure"] == "relative" for s in steps[1:5])
        assert steps[5]["measure"] == "total"
        assert steps[5]["coef"] is None

        sum_deltas = round(sum(s["delta_harvest_t"] for s in steps[:5]), 2)
        assert sum_deltas == res["gross_harvest_t"]
        assert steps[4]["after_harvest_t"] == res["gross_harvest_t"]
        assert steps[5]["after_harvest_t"] == res["gross_harvest_t"]
        assert steps[5]["delta_harvest_t"] == res["gross_harvest_t"]
        assert steps[5]["delta_yield_t_ha"] == res["yield_t_ha"]


def test_assess_weather_risk_triggers_and_fallback():
    """Проверка параметрических триггеров засухи, жары, переувлажнения и подстановки нормы."""
    # Норма
    normal = assess_weather_risk(219, 18.9)
    assert normal["used_norm_fallback"] is False
    assert normal["drought_trigger"] is False
    assert normal["heat_trigger"] is False
    assert normal["excess_rain_trigger"] is False
    assert normal["precip_anomaly_pct"] == 0.0
    assert normal["temp_anomaly_c"] == 0.0
    assert "Низкий" in normal["risk_level"]

    # Засуха + жара
    drought_heat = assess_weather_risk(153, 21.4)
    assert drought_heat["used_norm_fallback"] is False
    assert drought_heat["drought_trigger"] is True
    assert drought_heat["heat_trigger"] is True
    assert drought_heat["excess_rain_trigger"] is False
    assert drought_heat["precip_anomaly_pct"] < -20.0
    assert drought_heat["temp_anomaly_c"] == 2.5
    assert "засуха и жара" in drought_heat["risk_level"]

    # Переувлажнение без жары
    wet = assess_weather_risk(300, 18.0)
    assert wet["drought_trigger"] is False
    assert wet["heat_trigger"] is False
    assert wet["excess_rain_trigger"] is True
    assert "переувлажнение" in wet["risk_level"]

    # Обработка None (частичное и полное)
    fb_partial = assess_weather_risk(None, 21.0)
    assert fb_partial["used_norm_fallback"] is True
    assert fb_partial["used_precip_mm"] == 219
    assert fb_partial["used_temp_c"] == 21.0
    assert fb_partial["heat_trigger"] is True
    assert "жара" in fb_partial["risk_level"]

    fb_both = assess_weather_risk(None, None)
    assert fb_both["used_norm_fallback"] is True
    assert fb_both["used_precip_mm"] == 219
    assert fb_both["used_temp_c"] == 18.9
    assert "Низкий" in fb_both["risk_level"]


def test_field_economics_breakeven_and_edge_cases():
    """Проверка точки безубыточности и запаса прочности цены (включая нулевые цена/сбор)."""
    f1 = calculate_field_economics("Поле №1", "Озимая пшеница", 120, 498.80, 12000, 32000)
    assert f1["breakeven_price_rub_per_t"] == f1["cost_per_t"]
    assert f1["breakeven_yield_t_ha"] == round(32000 / 12000, 2)
    expected_margin = round((12000 - (120 * 32000 / 498.80)) / 12000 * 100, 1)
    assert f1["price_safety_margin_pct"] == expected_margin

    zero_price = calculate_field_economics("Поле 0₽", "Озимая пшеница", 100, 400, 0, 32000)
    assert zero_price["breakeven_yield_t_ha"] == 0.0
    assert zero_price["price_safety_margin_pct"] == 0.0

    zero_gross = calculate_field_economics("Поле 0т", "Озимая пшеница", 100, 0, 12000, 32000)
    assert zero_gross["breakeven_price_rub_per_t"] == 0.0
    assert zero_gross["price_safety_margin_pct"] == 0.0


def test_compare_sell_vs_store_scenarios_and_validation():
    """Проверка выгоды/невыгоды хранения, нулевого объёма и валидации входных параметров."""
    # Хранение выгодно (+15% к цене > порога безубыточности)
    profit = compare_sell_vs_store(
        volume_t=47.47,
        harvest_price_rub_per_t=12000,
        months=4,
        storage_rub_per_t_month=180,
        handling_rub_per_t=450,
        shrink_pct=1.0,
        expected_price_gain_pct=15.0,
    )
    assert profit["net_difference_rub"] > 0
    assert profit["recommended_action"] == "Хранить на элеваторе"
    assert profit["store_net_rub"] - profit["sell_now_net_rub"] == profit["net_difference_rub"]
    assert profit["breakeven_price_gain_pct"] < 15.0

    # Хранение невыгодно (+5% к цене не покрывает расходы и усушку)
    loss = compare_sell_vs_store(
        volume_t=47.47,
        harvest_price_rub_per_t=12000,
        months=4,
        storage_rub_per_t_month=180,
        handling_rub_per_t=450,
        shrink_pct=1.0,
        expected_price_gain_pct=5.0,
    )
    assert loss["net_difference_rub"] < 0
    assert loss["recommended_action"] == "Продать с поля в уборку"

    # Нулевой объём (излишка нет)
    zero = compare_sell_vs_store(volume_t=0.0, harvest_price_rub_per_t=12000)
    assert zero["recommended_action"] == "Излишка сверх своего склада нет"
    assert zero["sell_now_net_rub"] == 0
    assert zero["store_net_rub"] == 0
    assert zero["net_difference_rub"] == 0

    # Валидация невалидных входов
    with pytest.raises(ValueError):
        compare_sell_vs_store(volume_t=-1.0, harvest_price_rub_per_t=12000)
    with pytest.raises(ValueError):
        compare_sell_vs_store(volume_t=10.0, harvest_price_rub_per_t=12000, months=-2)
    with pytest.raises(ValueError):
        compare_sell_vs_store(volume_t=10.0, harvest_price_rub_per_t=12000, shrink_pct=-0.5)
    with pytest.raises(ValueError):
        compare_sell_vs_store(volume_t=10.0, harvest_price_rub_per_t=12000, shrink_pct=100.0)


def test_evaluate_financial_stress_test_demo_farm():
    """Стресс-тест по 3 сценариям на демо-хозяйстве: засуха — Умеренный риск, база/благоприятный — Устойчиво."""
    from model.data import DEFAULT_FIELDS, DEFAULT_STORAGE_CAPACITY_T, ECONOMICS_DEFAULTS

    scenarios = calculate_scenarios(DEFAULT_FIELDS)
    scenarios_econ = []
    for sc in scenarios:
        f_econs = [
            calculate_field_economics(
                field_name=f["field_name"],
                crop_name=f["crop_name"],
                area_ha=f["area_ha"],
                gross_harvest_t=f["gross_harvest_t"],
                price_rub_per_t=ECONOMICS_DEFAULTS[f["crop_key"]]["price_rub_per_t"],
                cost_rub_per_ha=ECONOMICS_DEFAULTS[f["crop_key"]]["cost_rub_per_ha"],
            )
            for f in sc["fields"]
        ]
        scenarios_econ.append(
            {
                "scenario_name": sc["scenario_name"],
                "farm_econ": calculate_farm_economics(f_econs, DEFAULT_STORAGE_CAPACITY_T),
            }
        )

    results = evaluate_financial_stress_test(scenarios_econ)
    assert len(results) == 3

    by_name = {r["scenario_name"]: r for r in results}
    assert by_name["Неблагоприятный"]["bank_risk_status"] == "Умеренный риск"
    assert by_name["Базовый"]["bank_risk_status"] == "Устойчиво"
    assert by_name["Благоприятный"]["bank_risk_status"] == "Устойчиво"
    for r in results:
        assert r["weakest_field_name"].startswith("Поле №1")

    # Проверка пустого списка полей
    empty = evaluate_financial_stress_test(
        [
            {
                "scenario_name": "Пустой",
                "farm_econ": calculate_farm_economics([], 650.0),
            }
        ]
    )
    assert empty[0]["weakest_field_name"] == "—"
    assert empty[0]["cost_coverage_ratio"] == 0.0
    assert empty[0]["bank_risk_status"] == "Высокий кассовый риск"
