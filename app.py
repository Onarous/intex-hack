# Веб-интерфейс калькулятора прогноза урожайности для платформы «Своё Фермерство».
# Вся математика вынесена в папку model/ — этот файл отвечает только за отображение и ввод.

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from model.calculator import (
    assess_weather_risk,
    calc_weather_coef,
    calculate_farm,
    calculate_field,
    calculate_scenarios,
    explain_yield_factors,
    get_base_yield,
)
from model.data import (
    AGRO_LEVELS,
    CLIMATE_NORM,
    CROPS,
    DEFAULT_FIELDS,
    DEFAULT_STORAGE_CAPACITY_T,
    ECONOMICS_DEFAULTS,
    GLOBAL_BENCHMARKS,
    PARAMETRIC_WEATHER_THRESHOLDS,
    REGION_NAME,
    SOIL_TYPES,
    STORAGE_ECONOMICS_DEFAULTS,
    WEATHER_SCENARIOS,
)
from model.economics import (
    calculate_farm_economics,
    calculate_field_economics,
    compare_sell_vs_store,
    evaluate_financial_stress_test,
)

st.set_page_config(
    page_title="Калькулятор урожайности — Своё Фермерство",
    page_icon="🌾",
    layout="wide",
)

# Минимальный CSS для баннера и цветных плашек.
# Общая палитра, фон и контраст текста задаются в .streamlit/config.toml.
st.markdown(
    """
    <style>
      .hero-box {
        background: linear-gradient(135deg, #0d3b1f 0%, #1f6e3d 100%);
        color: #ffffff;
        padding: 20px 24px;
        border-radius: 16px;
        margin-bottom: 18px;
      }
      .hero-box h1 { margin: 0 0 6px 0; font-size: 1.8rem; color: #ffffff; }
      .hero-box p { margin: 0; color: #d9f0df; font-size: 0.98rem; }
      .note-box {
        background: #fff9e6;
        border-left: 4px solid #d9822b;
        padding: 12px 16px;
        border-radius: 8px;
        margin: 8px 0;
        color: #4f3500;
      }
      .ok-box {
        background: #e9f6ec;
        border-left: 4px solid #2e7d32;
        padding: 12px 16px;
        border-radius: 8px;
        margin: 8px 0;
        color: #133b19;
      }
      .risk-box {
        background: #fdecea;
        border-left: 4px solid #c62828;
        padding: 12px 16px;
        border-radius: 8px;
        margin: 8px 0;
        color: #5f1414;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def fmt_num(value: float, digits: int = 0) -> str:
    """Форматирует число с пробелом между тысячами и запятой в дробной части."""
    text = f"{value:,.{digits}f}"
    return text.replace(",", " ").replace(".", ",")


def fmt_signed(value: float, digits: int = 0) -> str:
    """Форматирует число со знаком (+/-), пробелом тысяч и запятой в дробной части."""
    sign = "+" if value > 0 else ""
    return f"{sign}{fmt_num(value, digits)}"


def field_input_card(title: str, default_cfg: dict, key_prefix: str) -> dict:
    """Форма ввода параметров для одного участка."""
    crop_keys = list(CROPS.keys())
    crop_labels = {k: CROPS[k]["name"] for k in crop_keys}
    soil_options = ["Не указано"] + list(SOIL_TYPES.keys())
    agro_options = ["Не указано"] + list(AGRO_LEVELS.keys())

    with st.container(border=True):
        st.subheader(title)
        c1, c2 = st.columns(2)
        with c1:
            crop_key = st.selectbox(
                "Культура",
                options=crop_keys,
                index=crop_keys.index(default_cfg["crop_key"]),
                format_func=lambda k: crop_labels[k],
                key=f"{key_prefix}_crop",
            )
            area_ha = st.number_input(
                "Площадь участка, га",
                min_value=1.0,
                max_value=50000.0,
                value=float(default_cfg["area_ha"]),
                step=10.0,
                key=f"{key_prefix}_area",
                help="Меняет только валовой сбор (т), НЕ меняет урожайность (т/га).",
            )
        with c2:
            variety_options = ["Не указано"] + list(CROPS[crop_key]["varieties"].keys())
            default_var = default_cfg["variety"] if default_cfg["variety"] in variety_options else variety_options[1]
            variety_choice = st.selectbox(
                "Сорт / гибрид",
                options=variety_options,
                index=variety_options.index(default_var),
                key=f"{key_prefix}_variety_{crop_key}",
            )
            soil_choice = st.selectbox(
                "Тип почвы",
                options=soil_options,
                index=soil_options.index(default_cfg["soil"]),
                key=f"{key_prefix}_soil",
            )
        agro_choice = st.selectbox(
            "Уровень агротехники",
            options=agro_options,
            index=agro_options.index(default_cfg["agro"]),
            key=f"{key_prefix}_agro",
        )

    return {
        "field_name": title,
        "crop_key": crop_key,
        "area_ha": area_ha,
        "soil": None if soil_choice == "Не указано" else soil_choice,
        "variety": None if variety_choice == "Не указано" else variety_choice,
        "agro": None if agro_choice == "Не указано" else agro_choice,
    }


# Заголовок страницы
st.markdown(
    f"""
    <div class="hero-box">
      <h1>Калькулятор прогноза урожайности</h1>
      <p>Прототип для платформы «Своё Фермерство» · {REGION_NAME} · Озимая пшеница и подсолнечник</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Боковая панель — погода (общая для обоих полей хозяйства)
with st.sidebar:
    st.header("Погода сезона (май–август)")
    st.caption(
        f"Климатическая норма Воронежа: **{CLIMATE_NORM['precip_mm']} мм** осадков, "
        f"**{CLIMATE_NORM['temp_c']} °C** (источник: pogodaiklimat.ru)."
    )

    scenario_choice = st.radio(
        "Быстрый выбор сценария",
        options=["Базовый", "Неблагоприятный", "Благоприятный", "Свои значения"],
        index=0,
    )

    weather_unknown = st.checkbox(
        "Данные о погоде отсутствуют",
        value=False,
        help="Если прогноз на сезон неизвестен, модель подставит климатическую норму Воронежа и покажет предупреждение.",
    )

    if weather_unknown:
        precip_mm = None
        temp_c = None
        st.info("Осадки и температура не заданы — модель подставит климатическую норму и покажет предупреждение.")
    elif scenario_choice == "Неблагоприятный":
        precip_mm = WEATHER_SCENARIOS["unfavourable"]["precip_mm"]
        temp_c = WEATHER_SCENARIOS["unfavourable"]["temp_c"]
    elif scenario_choice == "Базовый":
        precip_mm = WEATHER_SCENARIOS["base"]["precip_mm"]
        temp_c = WEATHER_SCENARIOS["base"]["temp_c"]
    elif scenario_choice == "Благоприятный":
        precip_mm = WEATHER_SCENARIOS["favourable"]["precip_mm"]
        temp_c = WEATHER_SCENARIOS["favourable"]["temp_c"]
    else:
        precip_mm = st.slider("Осадки за май–август, мм", min_value=80, max_value=360, value=219, step=5)
        temp_c = st.slider("Средняя температура, °C", min_value=14.0, max_value=25.0, value=18.9, step=0.1)

    if not weather_unknown:
        precip_diff = precip_mm - CLIMATE_NORM["precip_mm"]
        temp_diff = round(temp_c - CLIMATE_NORM["temp_c"], 1)
        # Оцениваем направление влияния погоды по модели (чтобы жара +2,5 °C не красилась в зелёный)
        _, _, w_ref = calc_weather_coef("wheat", float(precip_mm), float(temp_c))
        precip_color = (
            "off" if precip_diff == 0 else ("green" if w_ref["precip_coef"] >= 1.0 else "red")
        )
        temp_color = (
            "off" if temp_diff == 0 else ("green" if w_ref["temp_coef"] >= 1.0 else "red")
        )
        st.metric(
            "Осадки",
            f"{precip_mm} мм",
            "в пределах нормы" if precip_diff == 0 else f"{fmt_signed(precip_diff, 0)} мм к норме",
            delta_color=precip_color,
            delta_arrow="off" if precip_diff == 0 else "auto",
        )
        st.metric(
            "Температура",
            f"{fmt_num(temp_c, 1)} °C",
            "в пределах нормы" if temp_diff == 0 else f"{fmt_signed(temp_diff, 1)} °C к норме",
            delta_color=temp_color,
            delta_arrow="off" if temp_diff == 0 else "auto",
        )

# Ввод параметров двух участков
col_f1, col_f2 = st.columns(2)
with col_f1:
    cfg1 = field_input_card(DEFAULT_FIELDS[0]["field_name"], DEFAULT_FIELDS[0], "field1")
with col_f2:
    cfg2 = field_input_card(DEFAULT_FIELDS[1]["field_name"], DEFAULT_FIELDS[1], "field2")

fields_config = [cfg1, cfg2]

if cfg1["crop_key"] == cfg2["crop_key"]:
    st.info(
        "По условию кейса на двух участках выращиваются разные культуры — "
        "сейчас на обоих полях выбрана одна и та же культура."
    )

# Расчёт через чистый модуль model/calculator.py
res1 = calculate_field(**cfg1, precip_mm=precip_mm, temp_c=temp_c)
res2 = calculate_field(**cfg2, precip_mm=precip_mm, temp_c=temp_c)
farm_res = calculate_farm([res1, res2])
scenarios_res = calculate_scenarios(fields_config)

# 4 понятные вкладки
tab_calc, tab_scenarios, tab_econ, tab_data = st.tabs(
    [
        "📊 Прогноз урожая",
        "🌦️ Сценарии погоды",
        "💰 Экономика и склад",
        "📋 Данные и проверки",
    ]
)

# ---------------------------------------------------------------------------
# ВКЛАДКА 1: ПРОГНОЗ УРОЖАЯ
# ---------------------------------------------------------------------------
with tab_calc:
    m1, m2, m3, m4 = st.columns(4)
    same_crop = res1["crop_key"] == res2["crop_key"]
    y1_label = f"Поле №1 ({res1['crop_name']})" if same_crop else f"Урожайность ({res1['crop_name']})"
    y2_label = f"Поле №2 ({res2['crop_name']})" if same_crop else f"Урожайность ({res2['crop_name']})"
    m1.metric("Общая площадь", f"{fmt_num(farm_res['total_area_ha'], 0)} га", border=True)
    m2.metric(y1_label, f"{fmt_num(res1['yield_t_ha'], 2)} т/га", border=True)
    m3.metric(y2_label, f"{fmt_num(res2['yield_t_ha'], 2)} т/га", border=True)
    m4.metric("Общий валовой сбор", f"{fmt_num(farm_res['total_harvest_t'], 2)} т", border=True)

    # Предупреждения, если часть данных отсутствует
    if farm_res["has_assumptions"]:
        st.markdown(
            '<div class="note-box"><strong>⚠️ В расчёте есть допущения (неполные данные):</strong></div>',
            unsafe_allow_html=True,
        )
        for warning in farm_res["warnings"]:
            st.warning(warning)
    else:
        st.markdown(
            '<div class="ok-box">✅ Все параметры двух участков и погоды заполнены — полнота данных 100%.</div>',
            unsafe_allow_html=True,
        )

    # Таблица разложения формулы по каждому полю
    st.subheader("Расчёт по каждому участку")
    table_rows = []
    for r in farm_res["fields"]:
        table_rows.append(
            {
                "Участок": r["field_name"],
                "Культура": r["crop_name"],
                "Площадь, га": r["area_ha"],
                "База, т/га": round(r["base_yield_t_ha"], 2),
                "K_почва": round(r["k_soil"], 2),
                "K_сорт": round(r["k_variety"], 2),
                "K_агро": round(r["k_agro"], 2),
                "K_погода": round(r["k_weather"], 2),
                "Урожайность, т/га": round(r["yield_t_ha"], 2),
                "Валовой сбор, т": round(r["gross_harvest_t"], 2),
                "Полнота, %": r["completeness_pct"],
            }
        )
    st.dataframe(
        pd.DataFrame(table_rows),
        width="stretch",
        hide_index=True,
        alt="Разложение расчёта урожайности и валового сбора по двум участкам хозяйства",
    )

    st.caption(
        "Формула: **Урожайность (т/га) = База × K_почва × K_сорт × K_агро × K_погода** · "
        "**Валовой сбор (т) = Урожайность × Площадь** "
        "(сбор считается по неокруглённой урожайности, в таблице показаны округлённые значения)."
    )

    # Два графика рядом: сбор по полям + влияние осадков на коэффициент погоды
    g1, g2 = st.columns(2)
    with g1:
        fig_bar = go.Figure(
            data=[
                go.Bar(
                    x=[f"{r['field_name']}<br>({r['crop_name']})" for r in farm_res["fields"]],
                    y=[r["gross_harvest_t"] for r in farm_res["fields"]],
                    marker_color=[CROPS[r["crop_key"]]["color"] for r in farm_res["fields"]],
                    text=[f"{fmt_num(r['gross_harvest_t'], 1)} т" for r in farm_res["fields"]],
                    textposition="outside",
                )
            ]
        )
        fig_bar.update_layout(
            title="Валовой сбор по участкам, т",
            yaxis_title="Тонны",
            height=360,
            margin=dict(t=48, b=30, l=20, r=20),
            plot_bgcolor="#ffffff",
        )
        st.plotly_chart(
            fig_bar,
            width="stretch",
            alt=(
                f"Валовой сбор по участкам: {res1['field_name']} — {fmt_num(res1['gross_harvest_t'], 1)} т, "
                f"{res2['field_name']} — {fmt_num(res2['gross_harvest_t'], 1)} т"
            ),
        )

    with g2:
        precip_grid = list(range(100, 341, 10))
        cur_temp = temp_c if temp_c is not None else CLIMATE_NORM["temp_c"]
        fig_sens = go.Figure()
        for ck in ("wheat", "sunflower"):
            y_vals = [
                round(calc_weather_coef(ck, float(p), cur_temp)[0], 3)
                for p in precip_grid
            ]
            fig_sens.add_trace(
                go.Scatter(
                    x=precip_grid,
                    y=y_vals,
                    mode="lines",
                    name=CROPS[ck]["name"],
                    line=dict(color=CROPS[ck]["color"], width=3),
                )
            )
        if precip_mm is None or precip_mm == CLIMATE_NORM["precip_mm"]:
            norm_label = (
                f"Норма (текущие): {CLIMATE_NORM['precip_mm']} мм"
                if precip_mm == CLIMATE_NORM["precip_mm"]
                else f"Норма: {CLIMATE_NORM['precip_mm']} мм"
            )
            fig_sens.add_vline(
                x=CLIMATE_NORM["precip_mm"],
                line_dash="dash",
                line_color="#1f6e3d",
                annotation_text=norm_label,
                annotation_position="top left",
            )
        else:
            fig_sens.add_vline(
                x=CLIMATE_NORM["precip_mm"],
                line_dash="dash",
                line_color="#666666",
                annotation_text=f"Норма: {CLIMATE_NORM['precip_mm']} мм",
                annotation_position="top right" if precip_mm < CLIMATE_NORM["precip_mm"] else "top left",
            )
            fig_sens.add_vline(
                x=precip_mm,
                line_dash="dot",
                line_color="#c62828",
                annotation_text=f"Текущие: {precip_mm} мм",
                annotation_position="top left" if precip_mm < CLIMATE_NORM["precip_mm"] else "top right",
            )
        fig_sens.update_layout(
            title=f"Влияние осадков на K_погода (при {cur_temp:.1f} °C)",
            xaxis_title="Осадки за май–август, мм",
            yaxis_title="Коэффициент K_погода",
            height=360,
            margin=dict(t=48, b=30, l=20, r=20),
            plot_bgcolor="#ffffff",
            legend=dict(orientation="h", y=-0.22),
        )
        st.plotly_chart(
            fig_sens,
            width="stretch",
            alt=(
                f"Зависимость погодного коэффициента K_погода от осадков за май–август "
                f"при температуре {cur_temp:.1f} °C для озимой пшеницы и подсолнечника"
            ),
        )

    st.divider()
    st.subheader("Факторный разбор урожая («водопад» по практике Climate FieldView)")
    st.caption(
        "Пошаговая раскладка валового сбора (в тоннах): от базовой урожайности региона к итогу "
        "через почву, сорт/гибрид, агротехнику и погоду."
    )
    wf_idx = st.radio(
        "Участок для факторного разбора",
        options=[0, 1],
        format_func=lambda i: f"{farm_res['fields'][i]['field_name']} ({farm_res['fields'][i]['crop_name']})",
        horizontal=True,
        key="waterfall_field_idx",
    )
    wf_field = farm_res["fields"][wf_idx]
    wf_rows = explain_yield_factors(wf_field)
    wf_max_val = max(abs(r["after_harvest_t"]) for r in wf_rows) if wf_rows else 1.0

    wf_texts = []
    for r in wf_rows:
        if r["measure"] == "relative":
            wf_texts.append(f"{fmt_signed(r['delta_harvest_t'], 2)} т")
        else:
            wf_texts.append(f"{fmt_num(r['delta_harvest_t'], 2)} т")

    fig_wf = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=[r["measure"] for r in wf_rows],
            x=[r["step"] for r in wf_rows],
            y=[r["delta_harvest_t"] for r in wf_rows],
            text=wf_texts,
            textposition="outside",
            connector={"line": {"color": "#78909c", "width": 1.5, "dash": "dot"}},
            increasing={"marker": {"color": "#2e7d32"}},
            decreasing={"marker": {"color": "#c62828"}},
            totals={"marker": {"color": "#0d3b1f"}},
        )
    )
    fig_wf.update_layout(
        title=f"Вклад факторов в валовой сбор: {wf_field['field_name']} ({wf_field['crop_name']}), т",
        yaxis_title="Тонны",
        yaxis=dict(range=[0, wf_max_val * 1.18]),
        height=380,
        margin=dict(t=52, b=36, l=24, r=24),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(color="#1f2933"),
    )
    wf_sum_steps = round(sum(r["delta_harvest_t"] for r in wf_rows[:-1]), 2)
    st.plotly_chart(
        fig_wf,
        width="stretch",
        alt=(
            f"Диаграмма водопада по факторам для {wf_field['field_name']}: "
            f"база {fmt_num(wf_rows[0]['delta_harvest_t'], 2)} т, итог {fmt_num(wf_field['gross_harvest_t'], 2)} т"
        ),
    )

    wf_table_rows = []
    for r in wf_rows:
        coef_label = "—" if r["coef"] is None else f"{r['coef']:.2f}"
        wf_table_rows.append(
            {
                "Шаг": r["step"],
                "Коэф.": coef_label,
                "Вклад / значение, т/га": (
                    f"{r['delta_yield_t_ha']:+.4f}" if r["measure"] == "relative" else f"{r['delta_yield_t_ha']:.4f}"
                ),
                "Вклад / итог, т": (
                    f"{r['delta_harvest_t']:+.2f}" if r["measure"] == "relative" else f"{r['delta_harvest_t']:.2f}"
                ),
                "Сбор после шага, т": f"{r['after_harvest_t']:.2f}",
            }
        )
    st.dataframe(
        pd.DataFrame(wf_table_rows),
        width="stretch",
        hide_index=True,
        alt="Таблица вклада каждого фактора в урожайность и валовой сбор выбранного участка",
    )
    st.caption(
        f"Контроль сходимости: сумма вкладов шагов 1–5 = **{fmt_num(wf_sum_steps, 2)} т**, "
        f"итоговый сбор участка = **{fmt_num(wf_field['gross_harvest_t'], 2)} т** "
        "(округление закрыто на шаге «Погода»)."
    )

# ---------------------------------------------------------------------------
# ВКЛАДКА 2: СЦЕНАРИИ ПОГОДЫ (ДОП. ЗАДАНИЕ +5 БАЛЛОВ)
# ---------------------------------------------------------------------------
with tab_scenarios:
    st.subheader("Сравнение трёх погодных сценариев")
    st.write(
        "Для текущих участков сравниваются **неблагоприятный**, **базовый** и **благоприятный** "
        "сезоны. Это показывает фермеру диапазон возможного урожая, а не одно «магическое» число."
    )

    unfav_t = scenarios_res[0]["total_harvest_t"]
    base_t = scenarios_res[1]["total_harvest_t"]
    fav_t = scenarios_res[2]["total_harvest_t"]
    min_t = min(unfav_t, base_t, fav_t)
    max_t = max(unfav_t, base_t, fav_t)

    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Неблагоприятный", f"{fmt_num(unfav_t, 2)} т", f"{fmt_signed(unfav_t - base_t, 2)} т к базе", border=True, height="stretch")
    s2.metric("Базовый (норма)", f"{fmt_num(base_t, 2)} т", "ориентир (норма)", delta_color="off", delta_arrow="off", border=True, height="stretch")
    s3.metric("Благоприятный", f"{fmt_num(fav_t, 2)} т", f"{fmt_signed(fav_t - base_t, 2)} т к базе", border=True, height="stretch")
    s4.metric("Диапазон (разброс)", f"{fmt_num(max_t - min_t, 2)} т", "макс. − мин.", delta_color="off", delta_arrow="off", border=True, height="stretch")

    trace1_name = f"Поле №1 ({res1['crop_name']})" if same_crop else res1["crop_name"]
    trace2_name = f"Поле №2 ({res2['crop_name']})" if same_crop else res2["crop_name"]
    fig_sc = go.Figure(
        data=[
            go.Bar(
                name=trace1_name,
                x=[s["scenario_name"] for s in scenarios_res],
                y=[s["fields"][0]["gross_harvest_t"] for s in scenarios_res],
                marker_color=CROPS[res1["crop_key"]]["color"],
            ),
            go.Bar(
                name=trace2_name,
                x=[s["scenario_name"] for s in scenarios_res],
                y=[s["fields"][1]["gross_harvest_t"] for s in scenarios_res],
                marker_color=CROPS[res2["crop_key"]]["color"],
            ),
        ]
    )
    fig_sc.update_layout(
        barmode="stack",
        title="Общий валовой сбор хозяйства по сценариям, т",
        yaxis_title="Тонны",
        height=380,
        plot_bgcolor="#ffffff",
    )
    st.plotly_chart(
        fig_sc,
        width="stretch",
        alt=(
            f"Сравнение общего сбора хозяйства по трём сценариям погоды: "
            f"от {fmt_num(min_t, 2)} т до {fmt_num(max_t, 2)} т"
        ),
    )

    col1_sc = f"Поле №1 ({res1['crop_name']}), т" if same_crop else f"{res1['crop_name']}, т"
    col2_sc = f"Поле №2 ({res2['crop_name']}), т" if same_crop else f"{res2['crop_name']}, т"
    sc_rows = []
    for s in scenarios_res:
        sc_rows.append(
            {
                "Сценарий": s["scenario_name"],
                "Осадки, мм": s["precip_mm"],
                "Температура, °C": s["temp_c"],
                col1_sc: s["fields"][0]["gross_harvest_t"],
                col2_sc: s["fields"][1]["gross_harvest_t"],
                "Итого, т": s["total_harvest_t"],
                "Обоснование": s["description"],
            }
        )
    st.dataframe(
        pd.DataFrame(sc_rows),
        width="stretch",
        hide_index=True,
        alt="Таблица сравнения неблагоприятного, базового и благоприятного сценариев погоды",
    )

    st.divider()
    st.subheader("Параметрический мониторинг погодного риска (по практике Arbol)")
    st.caption(
        f"Пороги триггеров относительно нормы Воронежа ({CLIMATE_NORM['precip_mm']} мм, {fmt_num(CLIMATE_NORM['temp_c'], 1)} °C): "
        f"засуха < **{PARAMETRIC_WEATHER_THRESHOLDS['drought_precip_mm']} мм** (−20%), "
        f"жара > **{fmt_num(PARAMETRIC_WEATHER_THRESHOLDS['heat_temp_c'], 1)} °C** (+1,5 °C), "
        f"переувлажнение > **{PARAMETRIC_WEATHER_THRESHOLDS['excess_precip_mm']} мм** (+30%)."
    )
    risk = assess_weather_risk(precip_mm, temp_c)
    active_triggers = []
    if risk["drought_trigger"]:
        active_triggers.append("Засуха")
    if risk["heat_trigger"]:
        active_triggers.append("Жара")
    if risk["excess_rain_trigger"]:
        active_triggers.append("Переувлажнение")

    if risk["risk_level"].startswith("Высокий"):
        risk_css = "risk-box"
        risk_icon = "🔴"
    elif risk["risk_level"].startswith("Повышенный"):
        risk_css = "note-box"
        risk_icon = "🟠"
    else:
        risk_css = "ok-box"
        risk_icon = "🟢"

    fallback_note = (
        " <em>(Данные о погоде не заданы — подставлена климатическая норма Воронежа.)</em>"
        if risk["used_norm_fallback"]
        else ""
    )
    st.markdown(
        f'<div class="{risk_css}">{risk_icon} <strong>Статус триггера: {risk["risk_level"]}</strong>'
        f'{fallback_note}<br>{risk["recommendation"]}</div>',
        unsafe_allow_html=True,
    )

    rm1, rm2, rm3 = st.columns(3)
    rm1.metric(
        "Аномалия осадков",
        f"{fmt_signed(risk['precip_anomaly_pct'], 1)} %",
        f"{fmt_num(risk['used_precip_mm'], 0)} мм (норма {CLIMATE_NORM['precip_mm']} мм)",
        delta_color="off",
        delta_arrow="off",
        border=True,
    )
    rm2.metric(
        "Аномалия температуры",
        f"{fmt_signed(risk['temp_anomaly_c'], 1)} °C",
        f"{fmt_num(risk['used_temp_c'], 1)} °C (норма {fmt_num(CLIMATE_NORM['temp_c'], 1)} °C)",
        delta_color="off",
        delta_arrow="off",
        border=True,
    )
    rm3.metric(
        "Активные триггеры",
        ", ".join(active_triggers) if active_triggers else "Нет",
        "из 3 параметрических порогов",
        delta_color="off",
        delta_arrow="off",
        border=True,
    )

    # Динамическое сравнение потерь двух культур в засушливом сценарии
    unfav_fields = scenarios_res[0]["fields"]
    base_fields = scenarios_res[1]["fields"]
    f1_drop_pct = (
        (unfav_fields[0]["gross_harvest_t"] - base_fields[0]["gross_harvest_t"])
        / base_fields[0]["gross_harvest_t"] * 100
        if base_fields[0]["gross_harvest_t"] > 0
        else 0.0
    )
    f2_drop_pct = (
        (unfav_fields[1]["gross_harvest_t"] - base_fields[1]["gross_harvest_t"])
        / base_fields[1]["gross_harvest_t"] * 100
        if base_fields[1]["gross_harvest_t"] > 0
        else 0.0
    )
    drought_labels = [
        f"{base_fields[0]['field_name']}<br>({base_fields[0]['crop_name']})",
        f"{base_fields[1]['field_name']}<br>({base_fields[1]['crop_name']})",
    ]
    drought_drops = [round(f1_drop_pct, 1), round(f2_drop_pct, 1)]
    fig_drop = go.Figure(
        data=[
            go.Bar(
                x=drought_labels,
                y=[abs(v) for v in drought_drops],
                marker_color=[CROPS[res1["crop_key"]]["color"], CROPS[res2["crop_key"]]["color"]],
                text=[f"{fmt_signed(v, 1)}%" for v in drought_drops],
                textposition="outside",
            )
        ]
    )
    fig_drop.update_layout(
        title="Потери валового сбора в неблагоприятном сценарии (к базе), %",
        yaxis_title="Снижение сбора, %",
        yaxis=dict(range=[0, max(10.0, max(abs(v) for v in drought_drops) * 1.25)]),
        height=300,
        margin=dict(t=48, b=32, l=24, r=24),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(color="#1f2933"),
    )
    st.plotly_chart(
        fig_drop,
        width="stretch",
        alt=(
            f"Сравнение потерь в засушливом сценарии: "
            f"{base_fields[0]['field_name']} ({base_fields[0]['crop_name']}) {fmt_signed(f1_drop_pct, 1)}%, "
            f"{base_fields[1]['field_name']} ({base_fields[1]['crop_name']}) {fmt_signed(f2_drop_pct, 1)}%"
        ),
    )
    st.caption(
        f"В засушливом сценарии ({scenarios_res[0]['precip_mm']} мм, {fmt_num(scenarios_res[0]['temp_c'], 1)} °C): "
        f"**{base_fields[0]['field_name']} ({base_fields[0]['crop_name']})** теряет **{fmt_signed(f1_drop_pct, 1)}%**, "
        f"**{base_fields[1]['field_name']} ({base_fields[1]['crop_name']})** — **{fmt_signed(f2_drop_pct, 1)}%**. "
        "Диверсификация культур снижает общий удар по валовому сбору хозяйства."
    )

# ---------------------------------------------------------------------------
# ВКЛАДКА 3: ЭКОНОМИКА И СКЛАД (СТРОГО ОТДЕЛЬНО ОТ МОДЕЛИ УРОЖАЙНОСТИ)
# ---------------------------------------------------------------------------
with tab_econ:
    st.subheader("Планирование выручки, затрат и места в хранилище")
    st.info(
        "Цены и затраты — **учебные значения**, они заданы в отдельном модуле `model/economics.py` "
        "и **не влияют** на расчёт урожайности."
    )

    e1, e2, e3 = st.columns(3)
    with e1:
        price1 = st.number_input(
            f"Цена (Поле №1 — {res1['crop_name']}), ₽/т",
            min_value=1000,
            max_value=200000,
            value=int(ECONOMICS_DEFAULTS[res1["crop_key"]]["price_rub_per_t"]),
            step=500,
            key=f"econ_price_1_{res1['crop_key']}",
        )
        cost1 = st.number_input(
            f"Затраты (Поле №1 — {res1['crop_name']}), ₽/га",
            min_value=1000,
            max_value=200000,
            value=int(ECONOMICS_DEFAULTS[res1["crop_key"]]["cost_rub_per_ha"]),
            step=1000,
            key=f"econ_cost_1_{res1['crop_key']}",
        )
    with e2:
        price2 = st.number_input(
            f"Цена (Поле №2 — {res2['crop_name']}), ₽/т",
            min_value=1000,
            max_value=200000,
            value=int(ECONOMICS_DEFAULTS[res2["crop_key"]]["price_rub_per_t"]),
            step=500,
            key=f"econ_price_2_{res2['crop_key']}",
        )
        cost2 = st.number_input(
            f"Затраты (Поле №2 — {res2['crop_name']}), ₽/га",
            min_value=1000,
            max_value=200000,
            value=int(ECONOMICS_DEFAULTS[res2["crop_key"]]["cost_rub_per_ha"]),
            step=1000,
            key=f"econ_cost_2_{res2['crop_key']}",
        )
    with e3:
        storage_cap = st.number_input(
            "Вместимость склада хозяйства, т",
            min_value=0.0,
            max_value=50000.0,
            value=float(DEFAULT_STORAGE_CAPACITY_T),
            step=50.0,
            key="econ_storage_cap",
        )

    ec1 = calculate_field_economics(
        res1["field_name"], res1["crop_name"], res1["area_ha"], res1["gross_harvest_t"], price1, cost1
    )
    ec2 = calculate_field_economics(
        res2["field_name"], res2["crop_name"], res2["area_ha"], res2["gross_harvest_t"], price2, cost2
    )
    farm_econ = calculate_farm_economics([ec1, ec2], storage_cap)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Ожидаемая выручка", f"{fmt_num(farm_econ['total_revenue_rub'])} ₽", border=True)
    k2.metric("Затраты", f"{fmt_num(farm_econ['total_cost_rub'])} ₽", border=True)
    k3.metric("Прибыль", f"{fmt_num(farm_econ['total_profit_rub'])} ₽", border=True)
    k4.metric("Рентабельность", f"{fmt_num(farm_econ['total_margin_pct'], 1)} %", border=True)

    if farm_econ["storage_ok"]:
        st.markdown(
            f'<div class="ok-box">✅ <strong>Места на складе хватает.</strong> '
            f'Ожидаемый сбор {fmt_num(farm_econ["total_harvest_t"], 2)} т из '
            f'{fmt_num(farm_econ["storage_capacity_t"], 0)} т '
            f'(свободно {fmt_num(farm_econ["storage_free_t"], 2)} т, загрузка {fmt_num(farm_econ["storage_utilization_pct"], 1)}%).</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div class="note-box">⚠️ <strong>Места на складе не хватает!</strong> '
            f'Ожидаемый сбор {fmt_num(farm_econ["total_harvest_t"], 2)} т, вместимость '
            f'{fmt_num(farm_econ["storage_capacity_t"], 0)} т (загрузка {fmt_num(farm_econ["storage_utilization_pct"], 1)}%). '
            f'Нужно дополнительно разместить или продать с поля: <strong>{fmt_num(farm_econ["storage_extra_needed_t"], 2)} т</strong>.</div>',
            unsafe_allow_html=True,
        )

    econ_rows = []
    for item in farm_econ["fields"]:
        econ_rows.append(
            {
                "Участок": item["field_name"],
                "Культура": item["crop_name"],
                "Сбор, т": item["gross_harvest_t"],
                "Выручка, ₽": int(item["revenue_rub"]),
                "Затраты, ₽": int(item["total_cost_rub"]),
                "Прибыль, ₽": int(item["profit_rub"]),
                "Себестоимость, ₽/т": int(item["cost_per_t"]),
                "Мин. урожайность, т/га": item["breakeven_yield_t_ha"],
                "Запас прочности по цене, %": item["price_safety_margin_pct"],
                "Рентабельность, %": item["margin_pct"],
            }
        )
    st.dataframe(
        pd.DataFrame(econ_rows),
        width="stretch",
        hide_index=True,
        alt="Таблица выручки, затрат, прибыли, себестоимости, точки безубыточности и рентабельности по участкам",
    )
    st.caption(
        "Примечание: **Себестоимость, ₽/т** равна цене безубыточности (при этой цене реализации прибыль поля равна 0 ₽). "
        "**Мин. урожайность, т/га** показывает порог покрытия затрат при заданной цене."
    )

    # Понятный график: выручка, затраты и прибыль
    econ_labels = [f"{e['field_name']}<br>({e['crop_name']})" for e in farm_econ["fields"]]
    fig_ec = go.Figure(
        data=[
            go.Bar(name="Выручка", x=econ_labels, y=[e["revenue_rub"] for e in farm_econ["fields"]], marker_color="#2e7d32"),
            go.Bar(name="Затраты", x=econ_labels, y=[e["total_cost_rub"] for e in farm_econ["fields"]], marker_color="#90a4ae"),
            go.Bar(name="Прибыль", x=econ_labels, y=[e["profit_rub"] for e in farm_econ["fields"]], marker_color="#d9822b"),
        ]
    )
    fig_ec.update_layout(
        barmode="group",
        title="Выручка, затраты и прибыль по участкам, ₽",
        yaxis_title="Рубли",
        height=350,
        plot_bgcolor="#ffffff",
    )
    st.plotly_chart(
        fig_ec,
        width="stretch",
        alt=(
            f"Финансовый прогноз по участкам: итого выручка {fmt_num(farm_econ['total_revenue_rub'])} ₽, "
            f"затраты {fmt_num(farm_econ['total_cost_rub'])} ₽, прибыль {fmt_num(farm_econ['total_profit_rub'])} ₽"
        ),
    )

    st.divider()
    st.subheader("Калькулятор решения «Продать с поля vs Хранить на элеваторе» (по практике Granular и Bushel)")
    if farm_econ["storage_extra_needed_t"] > 0:
        default_store_vol = float(farm_econ["storage_extra_needed_t"])
        st.caption(
            f"По умолчанию подставлен дефицит собственного склада: **{fmt_num(default_store_vol, 2)} т**. "
            "Тарифы и сезонный рост цены — учебные значения, их можно менять."
        )
    else:
        default_store_vol = 100.0
        st.caption(
            "Весь текущий урожай помещается на собственном складе — для сравнения вариантов можно задать "
            "любой объём вручную (по умолчанию **100,00 т**)."
        )

    # Синхронизируем объём по умолчанию при смене дефицита склада, сохраняя ручной ввод
    if st.session_state.get("_prev_default_store_vol") != default_store_vol:
        st.session_state["store_volume_t"] = default_store_vol
        st.session_state["_prev_default_store_vol"] = default_store_vol

    st1, st2, st3 = st.columns(3)
    with st1:
        store_field_idx = st.selectbox(
            "Поле / культура для сравнения",
            options=[0, 1],
            format_func=lambda i: f"{farm_econ['fields'][i]['field_name']} ({farm_econ['fields'][i]['crop_name']})",
            key="store_field_idx",
        )
        store_volume_t = st.number_input(
            "Объём для сравнения, т",
            min_value=0.0,
            max_value=1000000.0,
            step=10.0,
            key="store_volume_t",
        )
    with st2:
        store_months = st.number_input(
            "Срок хранения, мес.",
            min_value=0,
            max_value=24,
            value=int(STORAGE_ECONOMICS_DEFAULTS["months"]),
            step=1,
            key="store_months",
        )
        store_rate = st.number_input(
            "Тариф хранения, ₽/т/мес",
            min_value=0.0,
            max_value=5000.0,
            value=float(STORAGE_ECONOMICS_DEFAULTS["storage_rub_per_t_month"]),
            step=10.0,
            key="store_rate",
        )
    with st3:
        store_handling = st.number_input(
            "Приёмка и отгрузка, ₽/т",
            min_value=0.0,
            max_value=10000.0,
            value=float(STORAGE_ECONOMICS_DEFAULTS["handling_rub_per_t"]),
            step=50.0,
            key="store_handling",
        )
        sc1, sc2 = st.columns(2)
        with sc1:
            store_shrink = st.number_input(
                "Усушка, %",
                min_value=0.0,
                max_value=99.0,
                value=float(STORAGE_ECONOMICS_DEFAULTS["shrink_pct"]),
                step=0.1,
                key="store_shrink",
            )
        with sc2:
            store_gain = st.number_input(
                "Ожид. рост цены, %",
                min_value=-50.0,
                max_value=200.0,
                value=float(STORAGE_ECONOMICS_DEFAULTS["expected_price_gain_pct"]),
                step=1.0,
                key="store_gain",
            )

    selected_price = price1 if store_field_idx == 0 else price2
    store_res = compare_sell_vs_store(
        volume_t=float(store_volume_t),
        harvest_price_rub_per_t=float(selected_price),
        months=int(store_months),
        storage_rub_per_t_month=float(store_rate),
        handling_rub_per_t=float(store_handling),
        shrink_pct=float(store_shrink),
        expected_price_gain_pct=float(store_gain),
    )

    sm1, sm2, sm3, sm4 = st.columns(4)
    sm1.metric("С поля сейчас", f"{fmt_num(store_res['sell_now_net_rub'])} ₽", f"по {fmt_num(store_res['harvest_price_rub_per_t'])} ₽/т", delta_color="off", delta_arrow="off", border=True)
    sm2.metric("Через элеватор", f"{fmt_num(store_res['store_net_rub'])} ₽", f"услуги: −{fmt_num(store_res['elevator_cost_rub'])} ₽", delta_color="off", delta_arrow="off", border=True)
    sm3.metric("Разница (элеватор − поле)", f"{fmt_signed(store_res['net_difference_rub'])} ₽", border=True)
    sm4.metric(
        "Порог окупаемости цены",
        f"{fmt_signed(store_res['breakeven_price_gain_pct'], 1)} %",
        f"прогноз: {fmt_signed(store_res['expected_price_gain_pct'], 1)} %",
        delta_color="off",
        delta_arrow="off",
        border=True,
    )

    rec_css = "ok-box" if store_res["net_difference_rub"] > 0 else "note-box"
    rec_icon = "✅" if store_res["net_difference_rub"] > 0 else "💡"
    st.markdown(
        f'<div class="{rec_css}">{rec_icon} <strong>Рекомендация: {store_res["recommended_action"]}.</strong> '
        f'Товарный объём после усушки: <strong>{fmt_num(store_res["marketable_t"], 2)} т</strong> из '
        f'{fmt_num(store_res["volume_t"], 2)} т; ожидаемая цена через {store_res["months"]} мес.: '
        f'<strong>{fmt_num(store_res["future_price_rub_per_t"], 0)} ₽/т</strong>. '
        f'Хранение окупается при росте цены выше <strong>{fmt_signed(store_res["breakeven_price_gain_pct"], 1)}%</strong>.</div>',
        unsafe_allow_html=True,
    )

    st.divider()
    st.subheader("Финансовый стресс-тест по 3 сценариям погоды (по практике Traive / Banco do Brasil)")
    scenarios_econ_input = []
    for s in scenarios_res:
        s_f1, s_f2 = s["fields"][0], s["fields"][1]
        s_ec1 = calculate_field_economics(
            s_f1["field_name"], s_f1["crop_name"], s_f1["area_ha"], s_f1["gross_harvest_t"], price1, cost1
        )
        s_ec2 = calculate_field_economics(
            s_f2["field_name"], s_f2["crop_name"], s_f2["area_ha"], s_f2["gross_harvest_t"], price2, cost2
        )
        s_farm = calculate_farm_economics([s_ec1, s_ec2], storage_cap)
        scenarios_econ_input.append({"scenario_name": s["scenario_name"], "farm_econ": s_farm})

    stress_rows = evaluate_financial_stress_test(scenarios_econ_input)
    stress_df_rows = []
    for row in stress_rows:
        stress_df_rows.append(
            {
                "Сценарий": row["scenario_name"],
                "Сбор, т": row["total_harvest_t"],
                "Выручка, ₽": int(row["total_revenue_rub"]),
                "Затраты, ₽": int(row["total_cost_rub"]),
                "Прибыль, ₽": int(row["total_profit_rub"]),
                "Рентабельность, %": row["total_margin_pct"],
                "Покрытие затрат, ×": f"{row['cost_coverage_ratio']:.2f}×",
                "Самое уязвимое поле": row["weakest_field_name"],
                "Рентаб. поля, %": row["weakest_field_margin_pct"],
                "Статус риска": row["bank_risk_status"],
            }
        )
    st.dataframe(
        pd.DataFrame(stress_df_rows),
        width="stretch",
        hide_index=True,
        alt="Финансовый стресс-тест по трём сценариям погоды с покрытием затрат выручкой и статусом риска",
    )
    st.caption(
        "Пороги для оценки сезонного финансирования в «Своём Фермерстве»: "
        "**≥ 1,50×** и прибыль > 0 — «Устойчиво», **1,15–1,49×** — «Умеренный риск», "
        "**< 1,15×** — «Высокий кассовый риск» (учебные ориентиры)."
    )

# ---------------------------------------------------------------------------
# ВКЛАДКА 4: ДАННЫЕ И ТРИ ОБЯЗАТЕЛЬНЫЕ ПРОВЕРКИ
# ---------------------------------------------------------------------------
with tab_data:
    st.subheader("Источники базовой урожайности и допущения")
    src_rows = [
        {
            "Параметр": "База: озимая пшеница",
            "Значение": f"{get_base_yield('wheat'):.4f} (4,16)",
            "Ед. изм.": "т/га",
            "Источник": CROPS["wheat"]["source"],
            "Статус": CROPS["wheat"]["status"],
        },
        {
            "Параметр": "База: подсолнечник",
            "Значение": f"{get_base_yield('sunflower'):.4f} (2,48)",
            "Ед. изм.": "т/га",
            "Источник": CROPS["sunflower"]["source"],
            "Статус": CROPS["sunflower"]["status"],
        },
        {
            "Параметр": "Норма осадков (май–август)",
            "Значение": str(CLIMATE_NORM["precip_mm"]),
            "Ед. изм.": "мм",
            "Источник": CLIMATE_NORM["source"],
            "Статус": CLIMATE_NORM["status"],
        },
        {
            "Параметр": "Норма температуры (май–август)",
            "Значение": fmt_num(CLIMATE_NORM["temp_c"], 1),
            "Ед. изм.": "°C",
            "Источник": CLIMATE_NORM["source"],
            "Статус": CLIMATE_NORM["status"],
        },
        {
            "Параметр": "Коэффициенты почвы / сорта / агро / погоды",
            "Значение": "см. docs/parameters_sources.csv",
            "Ед. изм.": "коэф.",
            "Источник": "Госсорткомиссия (https://gossortrf.ru/) и экспертная калибровка",
            "Статус": "Допущение (экспертная модель)",
        },
        {
            "Параметр": "Цены и затраты",
            "Значение": (
                f"{fmt_num(ECONOMICS_DEFAULTS['wheat']['price_rub_per_t'])} / "
                f"{fmt_num(ECONOMICS_DEFAULTS['sunflower']['price_rub_per_t'])} ₽/т; "
                f"{fmt_num(ECONOMICS_DEFAULTS['wheat']['cost_rub_per_ha'])} / "
                f"{fmt_num(ECONOMICS_DEFAULTS['sunflower']['cost_rub_per_ha'])} ₽/га"
            ),
            "Ед. изм.": "₽/т, ₽/га",
            "Источник": "Ориентиры рынка РФ 2024–2025",
            "Статус": "Учебное значение (отдельно от модели)",
        },
    ]
    st.dataframe(
        pd.DataFrame(src_rows),
        width="stretch",
        hide_index=True,
        alt="Сводная таблица источников базовой урожайности, климатической нормы и допущений модели",
    )

    st.subheader("Три обязательные проверки (выполняются прямо сейчас)")
    # Проверка 1: два участка суммируются
    c1_f1 = calculate_field("Поле №1", "wheat", 120, "Чернозём обыкновенный", "Алексеич", "Базовая", 219, 18.9)
    c1_f2 = calculate_field("Поле №2", "sunflower", 80, "Чернозём обыкновенный", "Воронежский 638", "Базовая", 219, 18.9)
    c1_farm = calculate_farm([c1_f1, c1_f2])
    ok1 = abs(c1_farm["total_harvest_t"] - (c1_f1["gross_harvest_t"] + c1_f2["gross_harvest_t"])) < 0.01

    # Проверка 2: удвоение площади
    c2_double = calculate_field("Поле №1 (x2)", "wheat", 240, "Чернозём обыкновенный", "Алексеич", "Базовая", 219, 18.9)
    ok2 = (c2_double["yield_t_ha"] == c1_f1["yield_t_ha"]) and (
        abs(c2_double["gross_harvest_t"] - c1_f1["gross_harvest_t"] * 2) < 0.02
    )

    # Проверка 3а (частичный пропуск: почва и агротехника) и 3б (все 5 факторов)
    c3_partial = calculate_field("Поле №1 — Северное", "wheat", 120, soil=None, variety="Алексеич", agro=None, precip_mm=219, temp_c=18.9)
    ok3a = c3_partial["has_assumptions"] and len(c3_partial["warnings"]) == 2 and c3_partial["completeness_pct"] == 60
    c3_missing = calculate_field("Поле с пропусками", "wheat", 100, soil=None, variety=None, agro=None, precip_mm=None, temp_c=None)
    ok3b = c3_missing["has_assumptions"] and len(c3_missing["warnings"]) == 5 and c3_missing["completeness_pct"] == 0

    checks_df = pd.DataFrame(
        [
            {
                "Проверка": "1. Сумма двух участков",
                "Входные данные": "120 га пшеница + 80 га подсолнечник, норма погоды",
                "Ожидаемый результат": f"{c1_f1['gross_harvest_t']:.2f} + {c1_f2['gross_harvest_t']:.2f} = {c1_f1['gross_harvest_t'] + c1_f2['gross_harvest_t']:.2f} т",
                "Фактический результат": f"{c1_farm['total_harvest_t']:.2f} т",
                "Статус": "✅ Пройдено" if ok1 else "❌ Ошибка",
            },
            {
                "Проверка": "2. Удвоение площади",
                "Входные данные": "Пшеница: 120 га → 240 га при тех же условиях",
                "Ожидаемый результат": f"Урожайность {c1_f1['yield_t_ha']:.4f} т/га; сбор {c1_f1['gross_harvest_t']*2:.2f} т",
                "Фактический результат": f"Урожайность {c2_double['yield_t_ha']:.4f} т/га; сбор {c2_double['gross_harvest_t']:.2f} т",
                "Статус": "✅ Пройдено" if ok2 else "❌ Ошибка",
            },
            {
                "Проверка": "3а. Неполные данные (частично)",
                "Входные данные": "Поле №1 (пшеница, 120 га); почва и агротехника = не указано",
                "Ожидаемый результат": "Показаны допущения и подсказки (2 предупреждения, полнота 60%)",
                "Фактический результат": f"Предупреждений: {len(c3_partial['warnings'])}, полнота: {c3_partial['completeness_pct']}%",
                "Статус": "✅ Пройдено" if ok3a else "❌ Ошибка",
            },
            {
                "Проверка": "3б. Неполные данные (все 5)",
                "Входные данные": "Пшеница 100 га; почва, сорт, агро, осадки, температура = не указано",
                "Ожидаемый результат": "Показаны допущения и рекомендации (5 предупреждений, полнота 0%)",
                "Фактический результат": f"Предупреждений: {len(c3_missing['warnings'])}, полнота: {c3_missing['completeness_pct']}%",
                "Статус": "✅ Пройдено" if ok3b else "❌ Ошибка",
            },
        ]
    )
    st.dataframe(
        checks_df,
        width="stretch",
        hide_index=True,
        alt="Результаты трёх обязательных проверок калькулятора прогноза урожайности",
    )

    st.subheader("Главное ограничение точности модели")
    st.write(
        "Наша модель использует упрощённые мультипликативные коэффициенты и **суммарные** осадки/температуру "
        "за май–август. Она **не учитывает** распределение осадков по фазам роста, весенние заморозки "
        "(как в мае 2024 года), болезни/вредителей и точный анализ почвы (NPK, pH, гумус). "
        "Подключить агрохимический паспорт поля, подекадные данные погоды и историю поля — главный способ повысить точность."
    )

    st.divider()
    st.subheader("Мировые AgTech-практики, применённые в прототипе")
    bench_rows = [
        {
            "Мировой аналог": b["project"],
            "Страна и масштаб": b["country_and_scale"],
            "Реализованная функция": b["feature_in_app"],
            "Ценность для «Своего Фермерства»": b["value_for_rshb"],
            "Источник": b["source"],
            "Статус": b["status"],
        }
        for b in GLOBAL_BENCHMARKS
    ]
    st.dataframe(
        pd.DataFrame(bench_rows),
        width="stretch",
        hide_index=True,
        alt="Таблица мировых AgTech-практик, адаптированных в калькуляторе урожайности",
    )
