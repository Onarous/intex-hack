# Портативный демо-билд для электронной доски (Windows x64)

Команда **«RST | RaveStyle»** · Интех-хак 2026 · **100% офлайн**, без установки Python и без прав администратора.

## Скачать одним файлом (151 МБ)

**[⬇️ Скачать intekh-demo-win64.zip](https://github.com/Onarous/intex-hack/releases/download/demo-win64/intekh-demo-win64.zip)**

*(Страница предрелиза: [releases/tag/demo-win64](https://github.com/Onarous/intex-hack/releases/tag/demo-win64). Основное сданное решение — релиз [v1.0.6](https://github.com/Onarous/intex-hack/releases/tag/v1.0.6).)*

## Как запустить за 10 секунд

1. Распакуйте intekh-demo-win64.zip целиком (например, на Рабочий стол → папка usb_demo).
2. Запустите **START_ALL.bat** (откроет PDF-слайды и калькулятор) — или по отдельности:
   - 2_OPEN_SLIDES.bat — презентация PDF (F11 — полный экран)
   - 1_START_DEMO.bat — калькулятор в браузере (http://localhost:8501)
   - 3_RUN_TESTS.bat — прогон 11/11 автотестов pytest
3. Если Windows SmartScreen покажет предупреждение: **«Подробнее» → «Выполнить в любом случае»**.
4. Окно консоли с работающим калькулятором **не закрывать** до конца защиты.

## Что внутри архива

- python/ — портативный Python 3.11.9 (embed-amd64) + пакеты streamlit, plotly, pandas, pytest (включая cruntime140*.dll и msvcp140*.dll).
- pp/ — приложение, модель, отчёты и автотесты.
- presentation/ — PDF- и PPTX-презентация, речи участников (PDF и HTML).
- ИНСТРУКЦИЯ_ДЛЯ_ДОСКИ.txt — короткая памятка по стартовой проверке и масштабу доски.

Отдельно в этой ветке лежит презентация: [Intekh_Presentation_RST_RaveStyle.pdf](presentation/Intekh_Presentation_RST_RaveStyle.pdf).