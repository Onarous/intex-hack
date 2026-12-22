# Отдельный модуль экономики и планирования хранения.
# ВАЖНО: этот файл НЕ участвует в расчёте урожайности — он берёт готовые тонны и гектары.


def calculate_field_economics(
    field_name: str,
    crop_name: str,
    area_ha: float,
    gross_harvest_t: float,
    price_rub_per_t: float,
    cost_rub_per_ha: float,
) -> dict:
    """Считает выручку, затраты, прибыль, себестоимость тонны и рентабельность по полю."""
    revenue_rub = gross_harvest_t * price_rub_per_t
    total_cost_rub = area_ha * cost_rub_per_ha
    profit_rub = revenue_rub - total_cost_rub
    cost_per_t = total_cost_rub / gross_harvest_t if gross_harvest_t > 0 else 0.0
    margin_pct = (profit_rub / total_cost_rub * 100) if total_cost_rub > 0 else 0.0

    return {
        "field_name": field_name,
        "crop_name": crop_name,
        "area_ha": round(area_ha, 2),
        "gross_harvest_t": round(gross_harvest_t, 2),
        "price_rub_per_t": round(price_rub_per_t, 2),
        "cost_rub_per_ha": round(cost_rub_per_ha, 2),
        "revenue_rub": round(revenue_rub, 0),
        "total_cost_rub": round(total_cost_rub, 0),
        "profit_rub": round(profit_rub, 0),
        "cost_per_t": round(cost_per_t, 0),
        "margin_pct": round(margin_pct, 1),
        "breakeven_price_rub_per_t": round(cost_per_t, 0),
        "breakeven_yield_t_ha": round(cost_rub_per_ha / price_rub_per_t, 2) if price_rub_per_t > 0 else 0.0,
        "price_safety_margin_pct": (
            round((price_rub_per_t - cost_per_t) / price_rub_per_t * 100, 1)
            if (price_rub_per_t > 0 and gross_harvest_t > 0)
            else 0.0
        ),
    }


def calculate_farm_economics(
    field_econ_list: list[dict],
    storage_capacity_t: float,
) -> dict:
    """Считает итоговую экономику хозяйства и проверяет, хватит ли места на складе."""
    total_revenue = sum(item["revenue_rub"] for item in field_econ_list)
    total_cost = sum(item["total_cost_rub"] for item in field_econ_list)
    total_profit = total_revenue - total_cost
    total_harvest_t = sum(item["gross_harvest_t"] for item in field_econ_list)
    total_margin_pct = (total_profit / total_cost * 100) if total_cost > 0 else 0.0

    storage_diff_t = storage_capacity_t - total_harvest_t
    storage_ok = storage_diff_t >= 0
    extra_needed_t = 0.0 if storage_ok else abs(storage_diff_t)
    utilization_pct = (
        total_harvest_t / storage_capacity_t * 100 if storage_capacity_t > 0 else 0.0
    )

    return {
        "fields": field_econ_list,
        "total_revenue_rub": round(total_revenue, 0),
        "total_cost_rub": round(total_cost, 0),
        "total_profit_rub": round(total_profit, 0),
        "total_margin_pct": round(total_margin_pct, 1),
        "total_harvest_t": round(total_harvest_t, 2),
        "storage_capacity_t": round(storage_capacity_t, 2),
        "storage_ok": storage_ok,
        "storage_free_t": round(storage_diff_t if storage_ok else 0.0, 2),
        "storage_extra_needed_t": round(extra_needed_t, 2),
        "storage_utilization_pct": round(utilization_pct, 1),
    }


def compare_sell_vs_store(
    volume_t: float,
    harvest_price_rub_per_t: float,
    months: int = 4,
    storage_rub_per_t_month: float = 180.0,
    handling_rub_per_t: float = 450.0,
    shrink_pct: float = 1.0,
    expected_price_gain_pct: float = 15.0,
) -> dict:
    """Сравнивает продажу объёма с поля в уборку и хранение на элеваторе."""
    if volume_t < 0:
        raise ValueError("Объём зерна не может быть отрицательным.")
    if months < 0:
        raise ValueError("Срок хранения не может быть отрицательным.")
    if not (0 <= shrink_pct < 100):
        raise ValueError("Усушка и подработка должны быть в диапазоне [0, 100)%.")

    marketable_raw = volume_t * (1.0 - shrink_pct / 100.0)
    marketable_t = round(marketable_raw, 2)
    sell_now_net_rub = round(volume_t * harvest_price_rub_per_t, 0)
    future_price_rub_per_t = round(
        harvest_price_rub_per_t * (1.0 + expected_price_gain_pct / 100.0), 2
    )
    elevator_cost_raw = volume_t * (handling_rub_per_t + storage_rub_per_t_month * months)
    elevator_cost_rub = round(elevator_cost_raw, 0)
    store_net_rub = round(
        marketable_raw * harvest_price_rub_per_t * (1.0 + expected_price_gain_pct / 100.0)
        - elevator_cost_raw,
        0,
    )
    net_difference_rub = round(store_net_rub - sell_now_net_rub, 0)
    breakeven_price_gain_pct = (
        round(
            (
                (harvest_price_rub_per_t + handling_rub_per_t + storage_rub_per_t_month * months)
                / (harvest_price_rub_per_t * (1.0 - shrink_pct / 100.0))
                - 1.0
            )
            * 100.0,
            1,
        )
        if harvest_price_rub_per_t > 0
        else 0.0
    )

    if volume_t == 0:
        recommended_action = "Излишка сверх своего склада нет"
    elif net_difference_rub > 0:
        recommended_action = "Хранить на элеваторе"
    else:
        recommended_action = "Продать с поля в уборку"

    return {
        "volume_t": round(volume_t, 2),
        "harvest_price_rub_per_t": round(harvest_price_rub_per_t, 2),
        "months": months,
        "storage_rub_per_t_month": round(storage_rub_per_t_month, 2),
        "handling_rub_per_t": round(handling_rub_per_t, 2),
        "shrink_pct": round(shrink_pct, 2),
        "expected_price_gain_pct": round(expected_price_gain_pct, 1),
        "marketable_t": marketable_t,
        "future_price_rub_per_t": future_price_rub_per_t,
        "sell_now_net_rub": sell_now_net_rub,
        "elevator_cost_rub": elevator_cost_rub,
        "store_net_rub": store_net_rub,
        "net_difference_rub": net_difference_rub,
        "breakeven_price_gain_pct": breakeven_price_gain_pct,
        "recommended_action": recommended_action,
    }


def evaluate_financial_stress_test(scenarios_econ: list[dict]) -> list[dict]:
    """Оценивает финансовую устойчивость хозяйства и риск кассового разрыва по сценариям."""
    rows: list[dict] = []
    for item in scenarios_econ:
        farm_econ = item["farm_econ"]
        total_revenue = farm_econ["total_revenue_rub"]
        total_cost = farm_econ["total_cost_rub"]
        total_profit = farm_econ["total_profit_rub"]
        ratio = round(total_revenue / total_cost, 2) if total_cost > 0 else 0.0

        fields = farm_econ["fields"]
        if fields:
            weakest = min(fields, key=lambda f: f["margin_pct"])
            weakest_field_name = weakest["field_name"]
            weakest_field_margin_pct = weakest["margin_pct"]
        else:
            weakest_field_name = "—"
            weakest_field_margin_pct = 0.0

        if ratio >= 1.50 and total_profit > 0:
            bank_risk_status = "Устойчиво"
        elif 1.15 <= ratio < 1.50:
            bank_risk_status = "Умеренный риск"
        else:
            bank_risk_status = "Высокий кассовый риск"

        rows.append(
            {
                "scenario_name": item["scenario_name"],
                "total_harvest_t": farm_econ["total_harvest_t"],
                "total_revenue_rub": total_revenue,
                "total_cost_rub": total_cost,
                "total_profit_rub": total_profit,
                "total_margin_pct": farm_econ["total_margin_pct"],
                "cost_coverage_ratio": ratio,
                "weakest_field_name": weakest_field_name,
                "weakest_field_margin_pct": weakest_field_margin_pct,
                "bank_risk_status": bank_risk_status,
            }
        )
    return rows
