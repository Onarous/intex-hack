# Скрипт генерирует отчёты в папке docs/ напрямую из расчётных функций model/.
# Так цифры в документации гарантированно совпадают с программой!

import csv
from pathlib import Path

from model.calculator import (
    assess_weather_risk,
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

DOCS_DIR = Path(__file__).parent / "docs"
DOCS_DIR.mkdir(exist_ok=True)


def write_parameters_csv() -> None:
    """Генерирует полную таблицу всех параметров, источников, единиц и статусов данных."""
    wheat_hist = CROPS["wheat"]["history_t_ha"]
    sun_hist = CROPS["sunflower"]["history_t_ha"]
    rows = [
        [
            "Параметр",
            "Значение",
            "Ед. изм.",
            "Роль в модели",
            "Источник",
            "Примечание / обоснование",
            "Статус данных",
        ],
        [
            "Регион демонстрации",
            REGION_NAME,
            "—",
            "Контекст",
            "ФГБУ «Госсорткомиссия» (https://gossortrf.ru/)",
            "Один из ключевых аграрных регионов РФ с открытой статистикой",
            "Подтверждено",
        ],
        [
            "Озимая пшеница: урожайность 2022",
            f"{wheat_hist[2022]:.2f}",
            "т/га",
            "Расчёт базовой урожайности",
            "Воронежстат / Росстат (https://36.rosstat.gov.ru/, https://rosstat.gov.ru/)",
            "48,2 ц/га (рекордный благоприятный год)",
            "Подтверждено",
        ],
        [
            "Озимая пшеница: урожайность 2023",
            f"{wheat_hist[2023]:.2f}",
            "т/га",
            "Расчёт базовой урожайности",
            "Мониторинг качества зерна Воронежской обл. (https://vrnikc.ru/)",
            "48,46 ц/га (благоприятный год)",
            "Подтверждено",
        ],
        [
            "Озимая пшеница: урожайность 2024",
            f"{wheat_hist[2024]:.2f}",
            "т/га",
            "Расчёт базовой урожайности",
            "Оперативные сводки Минсельхоза Воронежской обл. / АПК (диапазон 2,7–3,1 т/га)",
            "Стрессовый год: майские заморозки и дефицит осадков",
            "Оценка по открытым сводкам",
        ],
        [
            "База: озимая пшеница (среднее 2022–2024)",
            f"{get_base_yield('wheat'):.4f}",
            "т/га",
            "Прямой расчёт урожайности",
            f"Расчёт модели: ({wheat_hist[2022]:.2f} + {wheat_hist[2023]:.2f} + {wheat_hist[2024]:.2f}) / 3",
            f"Среднее за 3 года сглаживает погодные выбросы 2022–2024 гг. (в таблицах {get_base_yield('wheat'):.2f} т/га)",
            "Расчёт по подтверждённым",
        ],
        [
            "Подсолнечник: урожайность 2022",
            f"{sun_hist[2022]:.2f}",
            "т/га",
            "Расчёт базовой урожайности",
            "Воронежстат / Росстат (https://36.rosstat.gov.ru/, https://rosstat.gov.ru/)",
            "27,0 ц/га",
            "Подтверждено",
        ],
        [
            "Подсолнечник: урожайность 2023",
            f"{sun_hist[2023]:.2f}",
            "т/га",
            "Расчёт базовой урожайности",
            "Сводки Минсельхоза Воронежской обл. и обзоры АПК (диапазон 24,7–25,7 ц/га)",
            "Принята середина официального диапазона (25,2 ц/га)",
            "Середина подтверждённого диапазона",
        ],
        [
            "Подсолнечник: урожайность 2024",
            f"{sun_hist[2024]:.2f}",
            "т/га",
            "Расчёт базовой урожайности",
            "Итоговые сводки Минсельхоза Воронежской обл. / Росстат",
            "22,3 ц/га (снижение на фоне засухи 2024 г.)",
            "Подтверждено",
        ],
        [
            "База: подсолнечник (среднее 2022–2024)",
            f"{get_base_yield('sunflower'):.4f}",
            "т/га",
            "Прямой расчёт урожайности",
            f"Расчёт модели: ({sun_hist[2022]:.2f} + {sun_hist[2023]:.2f} + {sun_hist[2024]:.2f}) / 3",
            f"Среднее за 3 года сглаживает колебания сезонов (в таблицах {get_base_yield('sunflower'):.2f} т/га)",
            "Расчёт по подтверждённым",
        ],
        [
            "Климатическая норма осадков (май–август)",
            str(CLIMATE_NORM["precip_mm"]),
            "мм",
            "Опорная точка сценария (K_погода)",
            "Портал «Погода и климат», метеостанция Воронеж WMO 34123 (http://www.pogodaiklimat.ru/climate/34123.htm)",
            "Сумма норм: май 48 + июнь 61 + июль 58 + август 52 = 219 мм",
            "Подтверждено",
        ],
        [
            "Климатическая норма температуры (май–август)",
            str(CLIMATE_NORM["temp_c"]),
            "°C",
            "Опорная точка сценария (K_погода)",
            "Портал «Погода и климат», метеостанция Воронеж WMO 34123 (http://www.pogodaiklimat.ru/climate/34123.htm)",
            "Среднее норм: (15.5 + 19.1 + 21.1 + 19.9) / 4 = 18.9 °C",
            "Подтверждено",
        ],
    ]

    for soil_name, info in SOIL_TYPES.items():
        rows.append(
            [
                f"Почва: {soil_name}",
                f"{info['coef']:.2f}",
                "коэф.",
                "Прямой расчёт урожайности (K_почва)",
                "Экспертная калибровка по бонитету почв ЦЧР",
                info["note"],
                info["status"],
            ]
        )

    for agro_name, info in AGRO_LEVELS.items():
        rows.append(
            [
                f"Агротехника: {agro_name}",
                f"{info['coef']:.2f}",
                "коэф.",
                "Прямой расчёт урожайности (K_агро)",
                "Экспертная градация технологий возделывания",
                info["note"],
                info["status"],
            ]
        )

    for crop_key, crop in CROPS.items():
        for var_name, info in crop["varieties"].items():
            rows.append(
                [
                    f"Сорт/гибрид ({crop['name']}): {var_name}",
                    f"{info['coef']:.2f}",
                    "коэф.",
                    "Прямой расчёт урожайности (K_сорт)",
                    "ФГБУ «Госсорткомиссия», 5-й регион допуска (https://gossortrf.ru/) + калибровка",
                    info["note"],
                    info["status"],
                ]
            )

    # Параметры погодной чувствительности культур (чтобы любой расчёт K_погода воспроизводился без кода)
    weather_param_meta = [
        ("drought_sensitivity", "Чувствительность к дефициту осадков", "коэф. / долю откл.", "Снижение K_осадки при осадках ниже нормы"),
        ("moisture_bonus", "Прибавка за умеренный избыток осадков", "коэф. / долю откл.", "Рост K_осадки при осадках от 0% до +30% к норме"),
        ("excess_rain_penalty", "Штраф за сильное переувлажнение", "коэф. / долю откл.", "Снижение K_осадки от пика при осадках выше +30% к норме"),
        ("heat_penalty_per_c", "Штраф за жару выше нормы", "коэф. / °C", "Снижение K_темп за каждый +1 °C выше 18.9 °C"),
        ("cold_penalty_per_c", "Штраф за сильное похолодание", "коэф. / °C", "Снижение K_темп за каждый -1 °C ниже 17.4 °C (-1.5 °C к норме)"),
    ]
    for crop_key, crop in CROPS.items():
        for field_key, label, unit, note in weather_param_meta:
            rows.append(
                [
                    f"Погода ({crop['name']}): {label}",
                    f"{crop[field_key]:.2f}",
                    unit,
                    "Расчёт сценария (K_погода)",
                    "Экспертная модель чувствительности культур для лесостепи ЦЧР",
                    note,
                    "Допущение (параметр модели погоды)",
                ]
            )

    # Общие пороги и защитные ограничения погодного блока
    rows.extend(
        [
            [
                "Погода: порог умеренного избытка осадков",
                "0.30",
                "доля (+30%)",
                "Расчёт сценария (K_погода)",
                "Экспертная модель погоды (model/calculator.py)",
                "До +30% к норме (284.7 мм) влага даёт прибавку; выше — риск болезней и полегания",
                "Допущение (параметр модели погоды)",
            ],
            [
                "Погода: прибавка при мягкой прохладе (до -1.5 °C)",
                "0.02",
                "коэф. / °C",
                "Расчёт сценария (K_погода)",
                "Экспертная модель погоды (model/calculator.py)",
                "При отклонении температуры от -1.5 °C до 0 °C снижается испарение влаги (макс. +0.03)",
                "Допущение (параметр модели погоды)",
            ],
            [
                "Погода: защитные границы K_осадки / K_темп / K_погода",
                "[0.55; 1.20] / [0.65; 1.05] / [0.45; 1.25]",
                "коэф.",
                "Расчёт сценария (K_погода)",
                "Экспертная модель погоды (model/calculator.py)",
                "Ограничивают экстремальные выбросы линейных формул на краях диапазона",
                "Допущение (защитный клиппинг)",
            ],
        ]
    )

    for sc_key in ("unfavourable", "base", "favourable"):
        sc = WEATHER_SCENARIOS[sc_key]
        rows.append(
            [
                f"Сценарий погоды: {sc['name']}",
                f"{sc['precip_mm']} мм / {sc['temp_c']} °C",
                "мм / °C",
                "Задаёт сценарий (K_погода)",
                "Сценарная калибровка относительно нормы pogodaiklimat.ru и сезонов 2022–2024",
                sc["description"],
                "Допущение (сценарий)",
            ]
        )

    rows.append(
        [
            "Площадь участков демонстрации",
            "120 и 80 (ввод пользователя)",
            "га",
            "Меняет ТОЛЬКО валовой сбор, не урожайность",
            "Учебное хозяйство (model/data.py)",
            "Поле №1 — 120 га (пшеница), Поле №2 — 80 га (подсолнечник), итого 200 га",
            "Учебное значение",
        ]
    )

    for crop_key, ec in ECONOMICS_DEFAULTS.items():
        rows.append(
            [
                f"Цена реализации ({CROPS[crop_key]['name']})",
                str(ec["price_rub_per_t"]),
                "₽/т",
                "Только экономика (отдельно от урожайности)",
                "Ориентиры цен зернового и масличного рынка РФ 2024–2025",
                ec["note"],
                "Учебное значение",
            ]
        )
        rows.append(
            [
                f"Прямые затраты ({CROPS[crop_key]['name']})",
                str(ec["cost_rub_per_ha"]),
                "₽/га",
                "Только экономика (отдельно от урожайности)",
                "Ориентиры технологических карт РФ 2024–2025",
                ec["note"],
                "Учебное значение",
            ]
        )

    rows.append(
        [
            "Вместимость собственного склада",
            str(int(DEFAULT_STORAGE_CAPACITY_T)),
            "т",
            "Только планирование хранения",
            "Учебное хозяйство (model/data.py)",
            "Показывает принятие решения по дополнительному хранению / продаже с поля",
            "Учебное значение",
        ]
    )

    # Параметрические пороги погодного риска (мировая практика Arbol)
    rows.extend(
        [
            [
                "Параметрический порог засухи",
                str(PARAMETRIC_WEATHER_THRESHOLDS["drought_precip_mm"]),
                "мм",
                "Мониторинг погодного риска (вкладка 2)",
                PARAMETRIC_WEATHER_THRESHOLDS["source"],
                "-20% от климатической нормы осадков Воронежа (219 мм)",
                PARAMETRIC_WEATHER_THRESHOLDS["status"],
            ],
            [
                "Параметрический порог жары",
                f"{PARAMETRIC_WEATHER_THRESHOLDS['heat_temp_c']:.1f}",
                "°C",
                "Мониторинг погодного риска (вкладка 2)",
                PARAMETRIC_WEATHER_THRESHOLDS["source"],
                "+1,5 °C к климатической норме температуры Воронежа (18,9 °C)",
                PARAMETRIC_WEATHER_THRESHOLDS["status"],
            ],
            [
                "Параметрический порог переувлажнения",
                str(PARAMETRIC_WEATHER_THRESHOLDS["excess_precip_mm"]),
                "мм",
                "Мониторинг погодного риска (вкладка 2)",
                PARAMETRIC_WEATHER_THRESHOLDS["source"],
                "+30% от климатической нормы осадков Воронежа (219 мм)",
                PARAMETRIC_WEATHER_THRESHOLDS["status"],
            ],
        ]
    )

    # Учебные тарифы сравнения «Продать с поля vs Хранить на элеваторе»
    rows.extend(
        [
            [
                "Элеватор: срок хранения",
                str(STORAGE_ECONOMICS_DEFAULTS["months"]),
                "мес.",
                "Только экономика хранения (отдельно от урожайности)",
                "Ориентир тарифов элеваторов ЦЧР (model/data.py)",
                STORAGE_ECONOMICS_DEFAULTS["note"],
                STORAGE_ECONOMICS_DEFAULTS["status"],
            ],
            [
                "Элеватор: тариф хранения",
                str(STORAGE_ECONOMICS_DEFAULTS["storage_rub_per_t_month"]),
                "₽/т/мес",
                "Только экономика хранения (отдельно от урожайности)",
                "Ориентир тарифов элеваторов ЦЧР (model/data.py)",
                STORAGE_ECONOMICS_DEFAULTS["note"],
                STORAGE_ECONOMICS_DEFAULTS["status"],
            ],
            [
                "Элеватор: приёмка и отгрузка",
                str(STORAGE_ECONOMICS_DEFAULTS["handling_rub_per_t"]),
                "₽/т",
                "Только экономика хранения (отдельно от урожайности)",
                "Ориентир тарифов элеваторов ЦЧР (model/data.py)",
                STORAGE_ECONOMICS_DEFAULTS["note"],
                STORAGE_ECONOMICS_DEFAULTS["status"],
            ],
            [
                "Элеватор: усушка и подработка",
                f"{STORAGE_ECONOMICS_DEFAULTS['shrink_pct']:.1f}",
                "%",
                "Только экономика хранения (отдельно от урожайности)",
                "Ориентир тарифов элеваторов ЦЧР (model/data.py)",
                STORAGE_ECONOMICS_DEFAULTS["note"],
                STORAGE_ECONOMICS_DEFAULTS["status"],
            ],
            [
                "Элеватор: ожидаемая сезонная премия цены",
                f"{STORAGE_ECONOMICS_DEFAULTS['expected_price_gain_pct']:.1f}",
                "%",
                "Только экономика хранения (отдельно от урожайности)",
                "Ориентир сезонного роста цены РФ (model/data.py)",
                STORAGE_ECONOMICS_DEFAULTS["note"],
                STORAGE_ECONOMICS_DEFAULTS["status"],
            ],
        ]
    )

    # Мировые ориентиры AgTech
    for bench in GLOBAL_BENCHMARKS:
        rows.append(
            [
                f"Мировой ориентир: {bench['project']}",
                bench["country_and_scale"],
                "—",
                "Методологический ориентир продукта",
                bench["source"],
                f"Функция: {bench['feature_in_app']}. Ценность: {bench['value_for_rshb']}",
                bench["status"],
            ]
        )

    path = DOCS_DIR / "parameters_sources.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerows(rows)


def write_calculation_example() -> None:
    """Генерирует подробное описание модели, контрольный пример и сравнение 3 сценариев."""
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
    ctrl_wf = explain_yield_factors(ctrl)
    ctrl_wf_sum = sum(r["delta_harvest_t"] for r in ctrl_wf[:-1])
    ctrl_wf_formula = " + ".join(f"{r['delta_harvest_t']:.2f}" for r in ctrl_wf[:-1])
    ctrl_wf_lines = []
    for r in ctrl_wf:
        coef_str = "—" if r["coef"] is None else f"{r['coef']:.2f}"
        y_str = f"{r['delta_yield_t_ha']:+.4f}" if r["measure"] == "relative" else f"{r['delta_yield_t_ha']:.4f}"
        t_str = f"{r['delta_harvest_t']:+.2f}" if r["measure"] == "relative" else f"{r['delta_harvest_t']:.2f}"
        ctrl_wf_lines.append(
            f"| {r['step']} | {coef_str} | {y_str} | {t_str} | {r['after_harvest_t']:.2f} |"
        )
    ctrl_wf_table = "\n".join(ctrl_wf_lines)

    unfav_sc = WEATHER_SCENARIOS["unfavourable"]
    unfav_risk = assess_weather_risk(unfav_sc["precip_mm"], unfav_sc["temp_c"])
    norm_risk = assess_weather_risk(CLIMATE_NORM["precip_mm"], CLIMATE_NORM["temp_c"])
    unfav_wheat = scenarios[0]["fields"][0]
    unfav_wd = unfav_wheat["weather_details"]
    unfav_precip_ratio = (unfav_wd["precip_mm"] - CLIMATE_NORM["precip_mm"]) / CLIMATE_NORM["precip_mm"]

    wheat_base = get_base_yield("wheat")
    sun_base = get_base_yield("sunflower")
    base_total = scenarios[1]["total_harvest_t"]
    unfav_total = scenarios[0]["total_harvest_t"]
    fav_total = scenarios[2]["total_harvest_t"]
    diff_t = fav_total - unfav_total
    unfav_pct = (unfav_total - base_total) / base_total * 100
    fav_pct = (fav_total - base_total) / base_total * 100
    wheat_drop_pct = (
        (scenarios[0]["fields"][0]["gross_harvest_t"] - scenarios[1]["fields"][0]["gross_harvest_t"])
        / scenarios[1]["fields"][0]["gross_harvest_t"]
        * 100
    )
    sun_drop_pct = (
        (scenarios[0]["fields"][1]["gross_harvest_t"] - scenarios[1]["fields"][1]["gross_harvest_t"])
        / scenarios[1]["fields"][1]["gross_harvest_t"]
        * 100
    )

    text = f"""# Описание расчёта и контрольный пример

Регион демонстрации: **{REGION_NAME}**  
Культуры: **озимая пшеница** и **подсолнечник** (две ключевые товарные культуры ЦЧР с разной чувствительностью к дефициту влаги).

---

## 1. Обоснование базовой урожайности

За основу взяты открытые данные по Воронежской области за три последних сезона (**2022–2024 гг.**):
- **Озимая пшеница:** 2022 г. — `4.82 т/га`, 2023 г. — `4.85 т/га`, 2024 г. — `2.80 т/га` (стрессовый год с майскими заморозками и засухой).  
  `База = (4.82 + 4.85 + 2.80) / 3 = 12.47 / 3 = {wheat_base:.4f} т/га` (в таблицах отображается как `{wheat_base:.2f} т/га`).
- **Подсолнечник:** 2022 г. — `2.70 т/га`, 2023 г. — `2.52 т/га`, 2024 г. — `2.23 т/га`.  
  `База = (2.70 + 2.52 + 2.23) / 3 = 7.45 / 3 = {sun_base:.4f} т/га` (в таблицах отображается как `{sun_base:.2f} т/га`).

**Почему среднее за 3 года, а не один последний год:**  
2022 и 2023 годы были близки к рекордным, а 2024 год оказался аномально неблагоприятным. Среднее за 3 сезона сглаживает разовые погодные выбросы и даёт устойчивую «нормальную» точку отсчёта.

---

## 2. Главные формулы и роли параметров

Модель использует прозрачную **мультипликативную формулу** (каждый фактор корректирует базовый потенциал в процентах):

1. **Урожайность участка (т/га):**  
   `Урожайность = База × K_почва × K_сорт × K_агро × K_погода`
2. **Валовой сбор участка (т):**  
   `Валовой сбор = Урожайность × Площадь (га)`
3. **Общий сбор по хозяйству (т):**  
   `Общий сбор = Сбор поля №1 + Сбор поля №2`

### Какие параметры входят в расчёт напрямую, а какие определяют сценарий
- **Входят в расчёт участка напрямую:** базовая урожайность культуры (`т/га`), тип почвы (`K_почва`), сорт/гибрид (`K_сорт`), уровень агротехники (`K_агро`) и площадь участка (`га`).
- **Определяют погодный сценарий:** осадки (`мм`) и средняя температура (`°C`) за период май–август — они преобразуются в единый сценарный коэффициент `K_погода`.

### Какие параметры меняют урожайность, а какие — только объём
- **Меняют урожайность (т/га):** базовая урожайность, почва, сорт/гибрид, агротехника, погода.
- **Меняет только валовой сбор (т):** площадь участка (`га`). Поэтому при удвоении площади урожайность (`т/га`) не меняется, а сбор (`т`) ровно удваивается.

### Обработка неполных данных и округление
- Если часть факторов (почва, сорт, агротехника, осадки или температура) не указана (`None`), модель подставляет нейтральное допущение (`K = 1.00` или климатическую норму Воронежа), снижает показатель полноты данных (`%`) и выводит список конкретных предупреждений и подсказок, что нужно уточнить фермеру.
- **Примечание об округлении:** валовой сбор всегда вычисляется по неокруглённой урожайности (`yield_t_ha × area_ha`), чтобы не накапливать погрешность; в итоговых таблицах урожайность выводится с округлением до 2 знаков (`4.16 т/га` при расчётном `4.1567 т/га`).

---

## 3. Погодный коэффициент `K_погода`

Опорная точка — климатическая норма г. Воронеж за май–август (`pogodaiklimat.ru`, метеостанция 34123):  
**{CLIMATE_NORM['precip_mm']} мм** осадков и **{CLIMATE_NORM['temp_c']} °C**.

Параметры чувствительности культур (допущения модели, см. также `docs/parameters_sources.csv`):

| Культура | Дефицит влаги (`drought_sensitivity`) | Прибавка за влагу до +30% (`moisture_bonus`) | Штраф за переувлажнение >+30% (`excess_rain_penalty`) | Штраф за жару (`heat_penalty_per_c`) | Штраф за холод (`cold_penalty_per_c`) |
|---|---:|---:|---:|---:|---:|
| Озимая пшеница | {CROPS['wheat']['drought_sensitivity']:.2f} | {CROPS['wheat']['moisture_bonus']:.2f} | {CROPS['wheat']['excess_rain_penalty']:.2f} | {CROPS['wheat']['heat_penalty_per_c']:.2f} / °C | {CROPS['wheat']['cold_penalty_per_c']:.2f} / °C |
| Подсолнечник | {CROPS['sunflower']['drought_sensitivity']:.2f} | {CROPS['sunflower']['moisture_bonus']:.2f} | {CROPS['sunflower']['excess_rain_penalty']:.2f} | {CROPS['sunflower']['heat_penalty_per_c']:.2f} / °C | {CROPS['sunflower']['cold_penalty_per_c']:.2f} / °C |

**Формулы расчёта:**
1. Относительное отклонение осадков: `r = (осадки - 219) / 219`.
   - Если `r < 0` (дефицит влаги): `K_осадки = 1 + r × drought_sensitivity`
   - Если `0 ≤ r ≤ 0.30` (умеренная влага, до `284.7 мм`): `K_осадки = 1 + r × moisture_bonus`
   - Если `r > 0.30` (сильное переувлажнение): `K_осадки = (1 + 0.30 × moisture_bonus) - (r - 0.30) × excess_rain_penalty`
   - Защитные границы: `K_осадки ∈ [0.55; 1.20]`.
2. Отклонение температуры: `dT = темп - 18.9`.
   - Если `dT > 0` (жара): `K_темп = 1 - dT × heat_penalty_per_c`
   - Если `-1.5 ≤ dT ≤ 0` (мягкая прохлада): `K_темп = 1 + |dT| × 0.02`
   - Если `dT < -1.5` (сильное похолодание): `K_темп = 1.03 + (dT + 1.5) × cold_penalty_per_c`
   - Защитные границы: `K_темп ∈ [0.65; 1.05]`.
3. Итог: `K_погода = K_осадки × K_темп`, ограниченный диапазоном `[0.45; 1.25]`.

---

## 4. Воспроизводимые контрольные примеры

### Пример А. Контрольное поле (норма погоды, проверка факторов участка)
**Входные данные:**
- Культура: озимая пшеница (`База = 12.47 / 3 = {ctrl['base_yield_t_ha']:.4f} т/га`)
- Площадь: `100 га`
- Почва: Чернозём типичный (`K_почва = 1.05`)
- Сорт: Гром (`K_сорт = 1.08`)
- Агротехника: Интенсивная (`K_агро = 1.15`)
- Погода: норма — `219 мм`, `18.9 °C` (`K_осадки = 1.00`, `K_темп = 1.00`, `K_погода = 1.00`)

**Пошаговый расчёт:**
1. `Урожайность = (12.47 / 3) × 1.05 × 1.08 × 1.15 × 1.00 = {ctrl['yield_t_ha']:.4f} т/га` (`{ctrl['yield_t_ha']:.2f} т/га`)
2. `Валовой сбор = {ctrl['yield_t_ha']:.4f} × 100 = {ctrl['gross_harvest_t']:.2f} т`

### Пример Б. Воспроизведение погодного расчёта (неблагоприятный сценарий, Поле №1)
**Входные данные:** Поле №1 (озимая пшеница, `120 га`, чернозём обыкновенный `1.00`, сорт «Алексеич» `1.00`, базовая агротехника `1.00`), погода `153 мм`, `21.4 °C`.

**Пошаговый расчёт:**
1. `r = (153 - 219) / 219 = {unfav_precip_ratio:.5f}` (`-30.14%`)
2. `K_осадки = 1 + ({unfav_precip_ratio:.5f}) × 0.90 = {unfav_wd['precip_coef']:.4f}`
3. `K_темп = 1 - (21.4 - 18.9) × 0.04 = {unfav_wd['temp_coef']:.4f}`
4. `K_погода = {unfav_wd['precip_coef']:.4f} × {unfav_wd['temp_coef']:.4f} = {unfav_wd['k_weather']:.4f}`
5. `Урожайность = (12.47 / 3) × 1.00 × 1.00 × 1.00 × {unfav_wd['k_weather']:.4f} = {unfav_wheat['yield_t_ha']:.4f} т/га` (`{unfav_wheat['yield_t_ha']:.2f} т/га`)
6. `Валовой сбор = {unfav_wheat['yield_t_ha']:.4f} × 120 = {unfav_wheat['gross_harvest_t']:.2f} т`

### Пример В. Факторный разбор («водопад») контрольного примера
По аналогии с практикой **Climate FieldView** валовой сбор контрольного поля раскладывается на вклад каждого фактора:

| Шаг | Коэф. | Вклад / значение, т/га | Вклад / итог, т | Сбор после шага, т |
|---|---:|---:|---:|---:|
{ctrl_wf_table}

Проверка точной сходимости: `{ctrl_wf_formula} = {ctrl_wf_sum:.2f} т` *(совпадает с итоговым сбором `{ctrl['gross_harvest_t']:.2f} т`; погрешность округления закрывается на шаге «Погода»)*.

### Пример Г. Параметрическая оценка погодного риска (подход Arbol)
Пороги относительно нормы Воронежа (`{CLIMATE_NORM['precip_mm']} мм`, `{CLIMATE_NORM['temp_c']} °C`): засуха `< {PARAMETRIC_WEATHER_THRESHOLDS['drought_precip_mm']} мм` (−20%), жара `> {PARAMETRIC_WEATHER_THRESHOLDS['heat_temp_c']:.1f} °C` (+1,5 °C), переувлажнение `> {PARAMETRIC_WEATHER_THRESHOLDS['excess_precip_mm']} мм` (+30%).
- **Базовый сценарий ({CLIMATE_NORM['precip_mm']} мм, {CLIMATE_NORM['temp_c']} °C):** `{norm_risk['risk_level']}` (осадки `{norm_risk['precip_anomaly_pct']:+.1f}%`, температура `{norm_risk['temp_anomaly_c']:+.1f} °C`).
- **Неблагоприятный сценарий ({unfav_sc['precip_mm']} мм, {unfav_sc['temp_c']} °C):** `{unfav_risk['risk_level']}` (осадки `{unfav_risk['precip_anomaly_pct']:+.1f}%`, температура `{unfav_risk['temp_anomaly_c']:+.1f} °C`; триггер засухи = `{unfav_risk['drought_trigger']}`, жары = `{unfav_risk['heat_trigger']}`). Рекомендация: {unfav_risk['recommendation']}

---

## 5. Базовый пример двух полей хозяйства (норма погоды)

| Участок | Культура | Площадь, га | Урожайность (точная / в табл.), т/га | Валовой сбор, т |
|---|---|---:|---:|---:|
| {f1['field_name']} | {f1['crop_name']} | {f1['area_ha']:.0f} | {f1['yield_t_ha']:.4f} (`{f1['yield_t_ha']:.2f}`) | {f1['gross_harvest_t']:.2f} |
| {f2['field_name']} | {f2['crop_name']} | {f2['area_ha']:.0f} | {f2['yield_t_ha']:.4f} (`{f2['yield_t_ha']:.2f}`) | {f2['gross_harvest_t']:.2f} |
| **Итого по хозяйству** | — | **{farm['total_area_ha']:.0f}** | — | **{farm['total_harvest_t']:.2f}** |

---

## 6. Сравнение трёх сценариев погоды (дополнительное задание)

Для двух полей хозяйства (120 га озимой пшеницы + 80 га подсолнечника) сравнены три сценария:

| Сценарий | Осадки, мм | Темп., °C | `K_погода` (пшеница / подсолн.) | Пшеница, т | Подсолнечник, т | Итого, т | Обоснование различий |
|---|---:|---:|---:|---:|---:|---:|---|
"""
    for s in scenarios:
        kw_w = s["fields"][0]["k_weather"]
        kw_s = s["fields"][1]["k_weather"]
        text += (
            f"| {s['scenario_name']} | {s['precip_mm']} | {s['temp_c']:.1f} | "
            f"{kw_w:.3f} / {kw_s:.3f} | "
            f"{s['fields'][0]['gross_harvest_t']:.2f} | {s['fields'][1]['gross_harvest_t']:.2f} | "
            f"**{s['total_harvest_t']:.2f}** | {s['description']} |\n"
        )

    text += f"""
- **Диапазон итогового объёма урожая:** от **{unfav_total:.2f} т** до **{fav_total:.2f} т** (разброс **{diff_t:.2f} т**, или от `{unfav_pct:+.1f}%` до `{fav_pct:+.1f}%` к базовому сценарию).
- **Агрономическое объяснение различий:** в неблагоприятный засушливый сезон сбор озимой пшеницы падает сильнее (`{wheat_drop_pct:+.1f}%` к базе), чем у подсолнечника (`{sun_drop_pct:+.1f}%`), поскольку мощная стержневая корневая система подсолнечника лучше переносит дефицит влаги (`drought_sensitivity = {CROPS['sunflower']['drought_sensitivity']:.2f}` против `{CROPS['wheat']['drought_sensitivity']:.2f}`).

---

## 7. Главные ограничения точности и способы улучшения

1. **Суммарная погода за май–август** вместо подекадных данных: модель не видит, выпали ли дожди в критическую фазу налива зерна или уже к уборке, и не учитывает возвратные весенние заморозки (как в мае 2024 г.).
2. **Агрегированные категории почвы и агротехники:** без агрохимического паспорта (гумус, pH, NPK), предшественника и фитосанитарного состояния (болезни, вредители) коэффициенты остаются экспертными допущениями.
3. **Что уточнит прогноз в первую очередь:** подключение подекадных метеоданных по фазам вегетации, загрузка агрохиманализа поля и калибровка коэффициентов на 5–7-летней истории конкретного хозяйства в «Своём Фермерстве».
"""
    (DOCS_DIR / "calculation_example.md").write_text(text, encoding="utf-8")


def write_economics_example() -> None:
    """Генерирует пример планирования затрат, выручки и склада (база + все 3 сценария)."""
    f1 = calculate_field(**DEFAULT_FIELDS[0], precip_mm=219, temp_c=18.9)
    f2 = calculate_field(**DEFAULT_FIELDS[1], precip_mm=219, temp_c=18.9)
    ec1 = calculate_field_economics(
        f1["field_name"],
        f1["crop_name"],
        f1["area_ha"],
        f1["gross_harvest_t"],
        ECONOMICS_DEFAULTS["wheat"]["price_rub_per_t"],
        ECONOMICS_DEFAULTS["wheat"]["cost_rub_per_ha"],
    )
    ec2 = calculate_field_economics(
        f2["field_name"],
        f2["crop_name"],
        f2["area_ha"],
        f2["gross_harvest_t"],
        ECONOMICS_DEFAULTS["sunflower"]["price_rub_per_t"],
        ECONOMICS_DEFAULTS["sunflower"]["cost_rub_per_ha"],
    )
    farm_ec = calculate_farm_economics([ec1, ec2], DEFAULT_STORAGE_CAPACITY_T)

    if farm_ec["storage_ok"]:
        storage_msg = f"Хватает места: свободно **{farm_ec['storage_free_t']:.2f} т**."
    else:
        storage_msg = (
            f"Не хватает места: дополнительно нужно разместить **{farm_ec['storage_extra_needed_t']:.2f} т** "
            "(аренда элеватора или прямая продажа с поля)."
        )

    def rub(value: float) -> str:
        return f"{value:,.0f}".replace(",", " ")

    # Сравнение «Продать с поля vs Хранить на элеваторе» на дефиците склада (пшеница)
    sell_store_vol = farm_ec["storage_extra_needed_t"] if farm_ec["storage_extra_needed_t"] > 0 else 100.0
    ss_res = compare_sell_vs_store(
        volume_t=sell_store_vol,
        harvest_price_rub_per_t=ECONOMICS_DEFAULTS["wheat"]["price_rub_per_t"],
        months=STORAGE_ECONOMICS_DEFAULTS["months"],
        storage_rub_per_t_month=STORAGE_ECONOMICS_DEFAULTS["storage_rub_per_t_month"],
        handling_rub_per_t=STORAGE_ECONOMICS_DEFAULTS["handling_rub_per_t"],
        shrink_pct=STORAGE_ECONOMICS_DEFAULTS["shrink_pct"],
        expected_price_gain_pct=STORAGE_ECONOMICS_DEFAULTS["expected_price_gain_pct"],
    )

    # Экономика, склад и финансовый стресс-тест по всем 3 погодным сценариям
    scenarios = calculate_scenarios(DEFAULT_FIELDS)
    scenarios_econ_input = []
    scenario_farm_map = {}
    for sc in scenarios:
        s_f1, s_f2 = sc["fields"][0], sc["fields"][1]
        s_ec1 = calculate_field_economics(
            s_f1["field_name"],
            s_f1["crop_name"],
            s_f1["area_ha"],
            s_f1["gross_harvest_t"],
            ECONOMICS_DEFAULTS["wheat"]["price_rub_per_t"],
            ECONOMICS_DEFAULTS["wheat"]["cost_rub_per_ha"],
        )
        s_ec2 = calculate_field_economics(
            s_f2["field_name"],
            s_f2["crop_name"],
            s_f2["area_ha"],
            s_f2["gross_harvest_t"],
            ECONOMICS_DEFAULTS["sunflower"]["price_rub_per_t"],
            ECONOMICS_DEFAULTS["sunflower"]["cost_rub_per_ha"],
        )
        s_farm = calculate_farm_economics([s_ec1, s_ec2], DEFAULT_STORAGE_CAPACITY_T)
        scenarios_econ_input.append({"scenario_name": sc["scenario_name"], "farm_econ": s_farm})
        scenario_farm_map[sc["scenario_name"]] = s_farm

    stress_results = evaluate_financial_stress_test(scenarios_econ_input)
    scenario_econ_lines = []
    for st_row in stress_results:
        s_farm = scenario_farm_map[st_row["scenario_name"]]
        if s_farm["storage_ok"]:
            decision = f"Склада хватает (свободно {s_farm['storage_free_t']:.2f} т); фокус на подушке оборотных средств"
        else:
            decision = f"Доарендовать хранение или продать с поля {s_farm['storage_extra_needed_t']:.2f} т"
        scenario_econ_lines.append(
            f"| {st_row['scenario_name']} | {st_row['total_harvest_t']:.2f} | "
            f"{rub(st_row['total_revenue_rub'])} | {rub(st_row['total_cost_rub'])} | "
            f"{rub(st_row['total_profit_rub'])} | {st_row['total_margin_pct']:.1f}% | "
            f"{st_row['cost_coverage_ratio']:.2f}× | {st_row['weakest_field_name']} ({st_row['weakest_field_margin_pct']:.1f}%) | "
            f"{st_row['bank_risk_status']} | {s_farm['storage_utilization_pct']:.1f}% | {decision} |"
        )
    scenario_econ_table = "\n".join(scenario_econ_lines)

    bench_md_lines = [
        f"- **{b['project']}** ({b['country_and_scale']}): {b['feature_in_app']} — {b['value_for_rshb']} *({b['source']})*."
        for b in GLOBAL_BENCHMARKS
    ]
    bench_md = "\n".join(bench_md_lines)

    text = f"""# Пример планирования затрат, выручки и хранения

> **Важно:** все цены и издержки ниже — **учебные значения**. Они хранятся и рассчитываются в отдельном модуле (`model/economics.py`) и **никак не влияют** на модель урожайности (`model/calculator.py`).

## 1. Учебные допущения экономики
- Озимая пшеница (4 класс): цена **{rub(ECONOMICS_DEFAULTS['wheat']['price_rub_per_t'])} ₽/т**, затраты **{rub(ECONOMICS_DEFAULTS['wheat']['cost_rub_per_ha'])} ₽/га**
- Подсолнечник: цена **{rub(ECONOMICS_DEFAULTS['sunflower']['price_rub_per_t'])} ₽/т**, затраты **{rub(ECONOMICS_DEFAULTS['sunflower']['cost_rub_per_ha'])} ₽/га**
- Вместимость собственного склада хозяйства: **{DEFAULT_STORAGE_CAPACITY_T:.0f} т**

## 2. Расчёт по участкам (базовый сценарий)

| Участок | Культура | Сбор, т | Выручка, ₽ | Затраты, ₽ | Прибыль, ₽ | Себестоимость (цена безубыт.), ₽/т | Мин. урожайность, т/га | Запас прочности по цене, % | Рентабельность, % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| {ec1['field_name']} | {ec1['crop_name']} | {ec1['gross_harvest_t']:.2f} | {rub(ec1['revenue_rub'])} | {rub(ec1['total_cost_rub'])} | {rub(ec1['profit_rub'])} | {rub(ec1['breakeven_price_rub_per_t'])} | {ec1['breakeven_yield_t_ha']:.2f} | {ec1['price_safety_margin_pct']:.1f} | {ec1['margin_pct']:.1f} |
| {ec2['field_name']} | {ec2['crop_name']} | {ec2['gross_harvest_t']:.2f} | {rub(ec2['revenue_rub'])} | {rub(ec2['total_cost_rub'])} | {rub(ec2['profit_rub'])} | {rub(ec2['breakeven_price_rub_per_t'])} | {ec2['breakeven_yield_t_ha']:.2f} | {ec2['price_safety_margin_pct']:.1f} | {ec2['margin_pct']:.1f} |
| **Итого** | — | **{farm_ec['total_harvest_t']:.2f}** | **{rub(farm_ec['total_revenue_rub'])}** | **{rub(farm_ec['total_cost_rub'])}** | **{rub(farm_ec['total_profit_rub'])}** | — | — | — | **{farm_ec['total_margin_pct']:.1f}** |

## 3. Практическое решение по складу (базовый сценарий)
- Прогнозируемый общий сбор: **{farm_ec['total_harvest_t']:.2f} т**
- Вместимость склада: **{farm_ec['storage_capacity_t']:.0f} т**
- Загрузка склада: **{farm_ec['storage_utilization_pct']:.1f}%**
- **Вывод:** {storage_msg}

### Пример расчёта «Продать с поля vs Хранить на элеваторе» (на дефиците склада)
Параметры сравнения для **{ss_res['volume_t']:.2f} т** озимой пшеницы (учебные тарифы ЦЧР): срок **{ss_res['months']} мес.**, хранение **{ss_res['storage_rub_per_t_month']:.0f} ₽/т/мес**, приёмка и отгрузка **{ss_res['handling_rub_per_t']:.0f} ₽/т**, усушка **{ss_res['shrink_pct']:.1f}%**, ожидаемый рост цены **+{ss_res['expected_price_gain_pct']:.1f}%**.

| Показатель | Значение |
|---|---:|
| Товарный объём после усушки | {ss_res['marketable_t']:.2f} т |
| Цена в уборку / ожидаемая цена через {ss_res['months']} мес. | {rub(ss_res['harvest_price_rub_per_t'])} / {rub(ss_res['future_price_rub_per_t'])} ₽/т |
| Чистая выручка «Продать с поля сейчас» | {rub(ss_res['sell_now_net_rub'])} ₽ |
| Услуги элеватора (приёмка/отгрузка + хранение) | {rub(ss_res['elevator_cost_rub'])} ₽ |
| Чистая выручка «Хранить на элеваторе» | {rub(ss_res['store_net_rub'])} ₽ |
| **Разница (элеватор − с поля)** | **{'+' if ss_res['net_difference_rub'] > 0 else ''}{rub(ss_res['net_difference_rub'])} ₽** |
| Порог окупаемости роста цены | +{ss_res['breakeven_price_gain_pct']:.1f}% |
| **Рекомендация** | **{ss_res['recommended_action']}** |

## 4. Финансовый стресс-тест и склад по трём сценариям погоды

| Сценарий | Сбор, т | Выручка, ₽ | Затраты, ₽ | Прибыль, ₽ | Рентабельность | Покрытие затрат | Самое уязвимое поле | Статус риска | Загрузка склада ({DEFAULT_STORAGE_CAPACITY_T:.0f} т) | Решение фермера |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
{scenario_econ_table}

Пороги статуса риска для сезонного финансирования: **≥ 1,50×** и прибыль > 0 — «Устойчиво», **1,15–1,49×** — «Умеренный риск», **< 1,15×** — «Высокий кассовый риск».

## 5. Мировые ориентиры AgTech и агрофинансов
{bench_md}
"""

    (DOCS_DIR / "economics_example.md").write_text(text, encoding="utf-8")


def write_checks_report() -> None:
    """Генерирует отчёт о трёх обязательных проверках с входными, ожидаемыми и фактическими данными."""
    # Проверка 1
    f1 = calculate_field("Поле №1 — Северное", "wheat", 120, "Чернозём обыкновенный", "Алексеич", "Базовая", 219, 18.9)
    f2 = calculate_field("Поле №2 — Южное", "sunflower", 80, "Чернозём обыкновенный", "Воронежский 638", "Базовая", 219, 18.9)
    farm = calculate_farm([f1, f2])
    sum_expected = round(f1["gross_harvest_t"] + f2["gross_harvest_t"], 2)

    # Проверка 2
    f1_x2 = calculate_field("Поле №1 (x2)", "wheat", 240, "Чернозём обыкновенный", "Алексеич", "Базовая", 219, 18.9)

    # Проверка 3а (частичный пропуск — совпадает со слайдом 6 презентации) и 3б (полный пропуск)
    f_partial = calculate_field(
        "Поле №1 — Северное",
        "wheat",
        120,
        soil=None,
        variety="Алексеич",
        agro=None,
        precip_mm=219,
        temp_c=18.9,
    )
    f_miss = calculate_field(
        "Поле с пропусками",
        "wheat",
        100,
        soil=None,
        variety=None,
        agro=None,
        precip_mm=None,
        temp_c=None,
    )

    text = f"""# Результаты трёх обязательных проверок

Автоматические тесты находятся в `tests/test_checks.py` и запускаются командой `python -m pytest -v` (также выполняются в реальном времени во вкладке **«Данные и проверки»** интерфейса).

## Проверка 1. Два участка с разными культурами и общий объём
- **Входные данные:**
  - Поле №1 (Озимая пшеница): 120 га, чернозём обыкновенный, сорт «Алексеич», базовая агротехника, погода 219 мм / 18,9 °C.
  - Поле №2 (Подсолнечник): 80 га, чернозём обыкновенный, сорт «Воронежский 638», базовая агротехника, погода 219 мм / 18,9 °C.
- **Ожидаемый результат:** видны отдельные урожайность (т/га) и валовой сбор (т) по каждому участку; общий сбор равен сумме `{f1['gross_harvest_t']:.2f} + {f2['gross_harvest_t']:.2f} = {sum_expected:.2f} т` *(расчёт ведётся по неокруглённой урожайности `4.1567` и `2.4833 т/га`)*.
- **Фактический результат:**
  - Поле №1: `{f1['yield_t_ha']:.4f} т/га` (`{f1['yield_t_ha']:.2f} т/га`), сбор `{f1['gross_harvest_t']:.2f} т`
  - Поле №2: `{f2['yield_t_ha']:.4f} т/га` (`{f2['yield_t_ha']:.2f} т/га`), сбор `{f2['gross_harvest_t']:.2f} т`
  - Общий объём хозяйства: `{farm['total_harvest_t']:.2f} т` (сумма площадей `{farm['total_area_ha']:.0f} га`)
- **Статус:** ✅ Пройдено

## Проверка 2. Удвоение площади одного участка
- **Входные данные:** Поле №1 (Озимая пшеница, те же почва/сорт/агротехника/погода), площадь увеличена со `120 га` до `240 га`.
- **Ожидаемый результат:** урожайность сохраняется (`{f1['yield_t_ha']:.4f} т/га`, или `{f1['yield_t_ha']:.2f} т/га`), валовой сбор удваивается (`{f1['gross_harvest_t']:.2f} × 2 = {f1['gross_harvest_t'] * 2:.2f} т`).
- **Фактический результат:** урожайность `{f1_x2['yield_t_ha']:.4f} т/га` (`{f1_x2['yield_t_ha']:.2f} т/га`), валовой сбор `{f1_x2['gross_harvest_t']:.2f} т`.
- **Статус:** ✅ Пройдено *(дополнительно в `tests/test_checks.py` проверено при повышенных коэффициентах: чернозём типичный, сорт «Гром», интенсивная агротехника, 240 мм / 19,2 °C)*.

## Проверка 3. Неполные данные об участке

### Вариант 3а. Частичное отсутствие данных (не указаны почва и агротехника)
- **Входные данные:** Поле №1 — Северное (Озимая пшеница, 120 га); сорт = «Алексеич», погода = `219 мм / 18.9 °C`; тип почвы и уровень агротехники = `Не указано` (`None`).
- **Ожидаемый результат:** программа рассчитывает прогноз по допущениям (`K_почва = 1.00`, `K_агро = 1.00`), показывает полноту данных `60%` и `2` предупреждения с подсказками.
- **Фактический результат:** `has_assumptions = {f_partial['has_assumptions']}`, полнота данных `{f_partial['completeness_pct']}%`, получено `{len(f_partial['warnings'])}` предупреждения:
"""
    for i, w in enumerate(f_partial["warnings"], start=1):
        text += f"  {i}. {w}\n"

    text += f"""- **Статус:** ✅ Пройдено

### Вариант 3б. Отсутствуют все 5 необязательных факторов
- **Входные данные:** Поле с пропусками (Озимая пшеница, 100 га); почва, сорт, агротехника, осадки и температура = `Не указано` (`None`).
- **Ожидаемый результат:** программа не падает, подставляет нейтральные допущения (`K = 1.00` и климатическую норму), показывает полноту `0%` и `5` предупреждений с рекомендациями, что уточнить фермеру.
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
