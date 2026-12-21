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
