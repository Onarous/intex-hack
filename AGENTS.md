# AGENTS.md — техническое руководство для разработки и ИИ-агентов

> Этот файл предназначен для внутренней работы команды и ИИ-агентов. Он **не входит** в итоговый архив для сдачи (исключён белым списком в `.github/workflows/release.yml`). Для жюри и проверяющих используется `README.md`.

## 1. Контекст проекта и дедлайны
- **Хакатон:** «Интех-хак» (РГАУ-МСХА им. К. А. Тимирязева, партнёр — РСХБ ИнТех).
- **Кейс:** «Калькулятор прогноза урожайности» для платформы «Своё Фермерство».
- **Заочная сдача:** до 22 декабря 2026 г., 23:59 МСК (сдаёт капитан команды: 1) архив `.zip` до 500 МБ; 2) презентация `.pdf` ровно на 7 слайдов до 50 МБ — загружается отдельно).
- **Очная защита:** 24 декабря 2026 г., 14:00 МСК.
- **Критерии оценки:**
  - Заочный раунд (50 б., оценивает ИИ): работа калькулятора (18), логика и данные (12), 3 проверки (10), практическая польза (5), доп. задание с 3 сценариями (5).
  - Очная защита (50 б., жюри): демонстрация в реальном времени (15), обоснование модели (10), практическое применение / склад (10), ответы на вопросы об ограничениях точности (10), презентация и выступление (5).

## 2. Архитектура и жёсткие инварианты
Код намеренно написан на простом базовом Python (`dict`, `list`, функции, без тяжёлых классов и ООП-абстракций), чтобы любой участник команды мог легко объяснить каждую строчку жюри.

### Правила, которые нельзя нарушать
1. **Изоляция экономики:** `model/economics.py` не должен импортировать `model/calculator.py` и никак влиять на расчёт урожайности (`т/га`) или сбора (`т`).
2. **Единый источник правды для отчётов:** файлы `docs/parameters_sources.csv`, `docs/calculation_example.md`, `docs/economics_example.md`, `docs/checks_report.md` **не правятся вручную** — правьте `model/` или `make_docs.py` и перегенерируйте через `python make_docs.py`.
3. **Разделение статусов данных:** в `model/data.py` и `docs/parameters_sources.csv` подтверждённые открытые данные всегда явно отделены от допущений и учебных значений.
4. **Автономность:** приложение должно запускаться и работать полностью локально, без обращений к внешним API во время работы.
5. **Оформление Streamlit:** светлая тема зафиксирована в `.streamlit/config.toml` (`base = "light"`), чтобы тёмная тема ОС/браузера не ломала контраст; у всех интерактивных виджетов с динамическими подписями должны быть уникальные `key=`, чтобы не возникал `StreamlitDuplicateElementId` при выборе одинаковых культур.
6. **Чистота `README.md`:** в `README.md` не писать про CI/CD, GitHub Releases, автосборки, агентов и файлы, не попадающие в архив (`AGENTS.md`, `docs/presentation_7_slides.md`).

## 3. Структура репозитория (полная)
- `README.md` — человекочитаемая инструкция для проверяющих (попадает в архив).
- `AGENTS.md` — этот служебный файл (не попадает в архив).
- `app.py` — Streamlit-интерфейс (4 вкладки).
- `.streamlit/config.toml` — фиксированная светлая тема (попадает в архив).
- `model/` — `data.py`, `calculator.py`, `economics.py`, `__init__.py`.
- `tests/test_checks.py` — автотесты (3 обязательные проверки, контрольный пример + расчёт `K_погода`, порядок сценариев, экономика/склад).
- `make_docs.py` — генератор 4 отчётов в `docs/`.
- `presentation/` — готовая презентация команды «RST | RaveStyle» на 7 слайдов (`Intekh_Presentation_RST_RaveStyle.pptx` и `.pdf`, не включается в `.zip`, но `.pdf` публикуется отдельным файлом в GitHub Releases).
- `docs/presentation_7_slides.md` — черновик текста для 7-слайдовой презентации (хранится в репо, но **не** включается в архив).
- `.github/workflows/release.yml` — CI/CD для автоматической проверки и публикации чистого `.zip` в GitHub Releases.

## 4. Локальные команды разработки и проверки
Рабочее окружение: Python 3.11 (`.venv`).

```powershell
# Запуск приложения
.\.venv\Scripts\streamlit.exe run app.py

# Автотесты (обязательные проверки)
.\.venv\Scripts\python.exe -m pytest -v

# Пересборка отчётов docs/ из model/
.\.venv\Scripts\python.exe make_docs.py

# Дымовой тест UI через AppTest
.\.venv\Scripts\python.exe -c "from streamlit.testing.v1 import AppTest; at = AppTest.from_file('app.py').run(timeout=30); assert not at.exception"
```

Для проверки живого сервера без браузера можно использовать Streamlit Agent API:
```powershell
.\.venv\Scripts\streamlit.exe run app.py --server.headless=true --server.address=127.0.0.1 --server.port=8765 --server.enableAgentApi=true
```
*(Не добавлять `enableAgentApi` в `.streamlit/config.toml`.)*

## 5. Автосборка и публикация релиза (GitHub Actions)
Репозиторий: `https://github.com/Onarous/intex-hack`

Workflow `.github/workflows/release.yml` запускается при пуше любого тега `v*` (или вручную через `workflow_dispatch`):
1. Ставит зависимости из `requirements.txt` на Python 3.11.
2. Запускает `python -m pytest -v`.
3. Пересобирает отчёты `python make_docs.py`.
4. Прогоняет дымовой тест `streamlit.testing.v1.AppTest`.
5. Пакует `.zip` (`intekh-hack-yield-calc-<tag>.zip`, корень `yield_calc/`) строго по **белому списку из 14 файлов**:
   - `README.md`, `requirements.txt`, `.streamlit/config.toml`, `app.py`, `make_docs.py`
   - `model/__init__.py`, `model/data.py`, `model/calculator.py`, `model/economics.py`
   - `tests/test_checks.py`
   - `docs/parameters_sources.csv`, `docs/calculation_example.md`, `docs/economics_example.md`, `docs/checks_report.md`
6. Проверяет лимит размера архива (≤ 500 МБ), валидирует `presentation/Intekh_Presentation_RST_RaveStyle.pdf` (ровно 7 слайдов, ≤ 50 МБ) и публикует **оба файла отдельно** в **GitHub Releases**.

**В архив намеренно НЕ попадают:** `AGENTS.md`, `presentation/`, `docs/presentation_7_slides.md`, `.github/`, `.gitignore`, `.venv/`, кэши.

### Как выпустить новую версию
```powershell
git add .
git commit -m "Краткое описание изменений"
git push origin main
git tag -a v1.0.2 -m "Описание релиза"
git push origin v1.0.2
```
После пуша тега проверить статус сборки: `gh run list --limit 1` / `gh run watch`.
