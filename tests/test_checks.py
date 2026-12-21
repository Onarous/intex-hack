# Автотесты: три обязательные проверки кейса + контрольный пример + сценарии + экономика.
# Запуск: pytest -v

import sys
from pathlib import Path

# Добавляем корень проекта в путь поиска модулей, чтобы работал и `pytest`, и `python -m pytest`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from model.calculator import (
    calculate_farm,
    calculate_field,
    calculate_scenarios,
    get_base_yield,
)
from model.economics import calculate_farm_economics, calculate_field_economics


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
