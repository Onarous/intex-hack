# Простая и прозрачная модель прогноза урожайности
# Никаких внешних библиотек — только базовый Python, чтобы легко объяснить на защите.

from model.data import (
    AGRO_LEVELS,
    CLIMATE_NORM,
    CROPS,
    SOIL_TYPES,
    WEATHER_SCENARIOS,
)


def get_base_yield(crop_key: str) -> float:
    """Базовая урожайность (т/га) = среднее арифметическое за 2022–2024 гг."""
    values = list(CROPS[crop_key]["history_t_ha"].values())
    return sum(values) / len(values)


def calc_weather_coef(
    crop_key: str,
    precip_mm: float | None,
    temp_c: float | None,
) -> tuple[float, list[str], dict]:
    """
    Считает погодный коэффициент относительно климатической нормы Воронежа.
    Возвращает: (k_weather, список_предупреждений, детали_расчёта).
    """
    crop = CROPS[crop_key]
    warnings: list[str] = []

    norm_precip = CLIMATE_NORM["precip_mm"]
    norm_temp = CLIMATE_NORM["temp_c"]

    # 1. Влияние осадков
    if precip_mm is None:
        used_precip = norm_precip
        warnings.append(
            f"Осадки не указаны — принята климатическая норма Воронежа ({norm_precip} мм). "
            "Уточните прогноз или данные ближайшей метеостанции."
        )
    else:
        used_precip = precip_mm

    precip_ratio = (used_precip - norm_precip) / norm_precip
    if precip_ratio < 0:
        # Дефицит влаги снижает урожайность пропорционально чувствительности культуры
        precip_coef = 1.0 + precip_ratio * crop["drought_sensitivity"]
    elif precip_ratio <= 0.30:
        # В засушливой лесостепи ЦЧР умеренная прибавка влаги (до +30%) повышает урожай
        precip_coef = 1.0 + precip_ratio * crop["moisture_bonus"]
    else:
        # Сильное переувлажнение (выше +30% к норме) снижает урожай из-за болезней и полегания
        peak_bonus = 1.0 + 0.30 * crop["moisture_bonus"]
        precip_coef = peak_bonus - (precip_ratio - 0.30) * crop["excess_rain_penalty"]

    precip_coef = max(0.55, min(1.20, precip_coef))

    # 2. Влияние температуры
    if temp_c is None:
        used_temp = norm_temp
        warnings.append(
            f"Температура не указана — принята климатическая норма Воронежа ({norm_temp} °C). "
            "Уточните среднемесячный прогноз температуры за май–август."
        )
    else:
        used_temp = temp_c

    temp_diff = used_temp - norm_temp
    if temp_diff > 0:
        # Жара выше нормы усиливает испарение и снижает урожай
        temp_coef = 1.0 - temp_diff * crop["heat_penalty_per_c"]
    elif temp_diff >= -1.5:
        # Чуть более прохладное лето (до -1,5 °C) снижает тепловой стресс
        temp_coef = 1.0 + abs(temp_diff) * 0.02
    else:
        # Сильное похолодание замедляет развитие растений
        temp_coef = 1.03 + (temp_diff + 1.5) * crop["cold_penalty_per_c"]

    temp_coef = max(0.65, min(1.05, temp_coef))

    # 3. Итоговый погодный коэффициент (ограничиваем разумными пределами)
    k_weather = max(0.45, min(1.25, precip_coef * temp_coef))

    details = {
        "precip_mm": used_precip,
        "temp_c": used_temp,
        "precip_coef": round(precip_coef, 4),
        "temp_coef": round(temp_coef, 4),
        "k_weather": round(k_weather, 4),
    }
    return k_weather, warnings, details


def calculate_field(
    field_name: str,
    crop_key: str,
    area_ha: float,
    soil: str | None = None,
    variety: str | None = None,
    agro: str | None = None,
    precip_mm: float | None = None,
    temp_c: float | None = None,
) -> dict:
    """
    Рассчитывает прогноз по одному участку.

    Формула:
      Урожайность (т/га) = База × K_почва × K_сорт × K_агро × K_погода
      Валовой сбор (т)   = Урожайность (т/га) × Площадь (га)

    Если какой-то параметр не указан (None), ставится нейтральный коэффициент 1.00
    (или климатическая норма для погоды) и добавляется предупреждение.
    """
    if area_ha <= 0:
        raise ValueError("Площадь участка должна быть больше 0 га.")
    if crop_key not in CROPS:
        raise ValueError(f"Неизвестная культура: {crop_key}")

    crop = CROPS[crop_key]
    base_yield = get_base_yield(crop_key)
    warnings: list[str] = []
    missing_count = 0
    total_optional_factors = 5  # почва, сорт, агротехника, осадки, температура

    # Почва
    if soil is None or soil not in SOIL_TYPES:
        k_soil = 1.00
        missing_count += 1
        warnings.append(
            "Тип почвы не указан — принято допущение K_почва = 1,00 (как для чернозёма обыкновенного). "
            "Уточните тип почвы и содержание гумуса по агрохимическому паспорту."
        )
    else:
        k_soil = SOIL_TYPES[soil]["coef"]

    # Сорт / гибрид
    if variety is None or variety not in crop["varieties"]:
        k_variety = 1.00
        missing_count += 1
        warnings.append(
            "Сорт/гибрид не указан — принято допущение K_сорт = 1,00 (среднерегиональный уровень). "
            "Уточните конкретный сорт и репродукцию семян."
        )
    else:
        k_variety = crop["varieties"][variety]["coef"]

    # Агротехника
    if agro is None or agro not in AGRO_LEVELS:
        k_agro = 1.00
        missing_count += 1
        warnings.append(
            "Уровень агротехники не указан — принято допущение K_агро = 1,00 (базовая технология). "
            "Уточните план внесения удобрений, СЗР и предшественника."
        )
    else:
        k_agro = AGRO_LEVELS[agro]["coef"]

    # Погода
    if precip_mm is None:
        missing_count += 1
    if temp_c is None:
        missing_count += 1
    k_weather, weather_warnings, weather_details = calc_weather_coef(
        crop_key=crop_key,
        precip_mm=precip_mm,
        temp_c=temp_c,
    )
    warnings.extend(weather_warnings)

    # Главные две формулы модели
    yield_t_ha = base_yield * k_soil * k_variety * k_agro * k_weather
    gross_harvest_t = yield_t_ha * area_ha

    completeness_pct = round((total_optional_factors - missing_count) / total_optional_factors * 100)

    return {
        "field_name": field_name,
        "crop_key": crop_key,
        "crop_name": crop["name"],
        "area_ha": round(area_ha, 2),
        "soil": soil or "Не указано",
        "variety": variety or "Не указано",
        "agro": agro or "Не указано",
        "base_yield_t_ha": round(base_yield, 4),
        "k_soil": round(k_soil, 4),
        "k_variety": round(k_variety, 4),
        "k_agro": round(k_agro, 4),
        "k_weather": round(k_weather, 4),
        "weather_details": weather_details,
        "yield_t_ha": round(yield_t_ha, 4),
        "gross_harvest_t": round(gross_harvest_t, 2),
        "completeness_pct": completeness_pct,
        "has_assumptions": len(warnings) > 0,
        "warnings": warnings,
    }


def calculate_farm(fields_results: list[dict]) -> dict:
    """Суммирует результаты по всем участкам хозяйства."""
    total_area_ha = sum(item["area_ha"] for item in fields_results)
    total_harvest_t = sum(item["gross_harvest_t"] for item in fields_results)
    all_warnings = []
    for item in fields_results:
        for w in item["warnings"]:
            all_warnings.append(f"{item['field_name']}: {w}")

    return {
        "fields": fields_results,
        "total_area_ha": round(total_area_ha, 2),
        "total_harvest_t": round(total_harvest_t, 2),
        "has_assumptions": len(all_warnings) > 0,
        "warnings": all_warnings,
    }


def calculate_scenarios(fields_config: list[dict]) -> list[dict]:
    """
    Сравнивает 3 погодных сценария (дополнительное задание):
    неблагоприятный, базовый и благоприятный.
    """
    scenario_rows = []
    for key in ("unfavourable", "base", "favourable"):
        sc = WEATHER_SCENARIOS[key]
        field_results = []
        for cfg in fields_config:
            res = calculate_field(
                field_name=cfg["field_name"],
                crop_key=cfg["crop_key"],
                area_ha=cfg["area_ha"],
                soil=cfg.get("soil"),
                variety=cfg.get("variety"),
                agro=cfg.get("agro"),
                precip_mm=sc["precip_mm"],
                temp_c=sc["temp_c"],
            )
            field_results.append(res)

        farm = calculate_farm(field_results)
        scenario_rows.append(
            {
                "scenario_key": key,
                "scenario_name": sc["name"],
                "precip_mm": sc["precip_mm"],
                "temp_c": sc["temp_c"],
                "description": sc["description"],
                "total_harvest_t": farm["total_harvest_t"],
                "fields": field_results,
            }
        )
    return scenario_rows
