# openedu-solution

> Автоматический решатель тестов для платформы [Открытое образование](https://openedu.ru) (OpenEdu / edX).

---

## Возможности

| Тип вопроса | Поддержка |
|---|---|
| Одиночный выбор | ✅ |
| Множественный выбор | ✅ |
| Поле ввода текста | ✅ |
| Выпадающий список | ✅ |
| Таблицы соответствий | ✅ |
| Кроссворд | ✅ |
| Изображения (vision) | ✅ GPT-4o |

**Дополнительно:**
- Кэширование ответов (не тратит токены на уже решённые задания)
- Поддержка нескольких LLM: OpenAI, Mistral, OpenRouter
- Авторизация через email или UrFU SSO
- Сохранение/загрузка ответов из файла (без LLM)
- Пакетный решатель для массовой обработки курса
- Скрипты исправления неверных ответов

---

## Быстрый старт

```bash
git clone https://github.com/your-username/openedu-solution.git
cd openedu-solution
pip install -r requirements.txt

# Создайте userdata/config.json с ключом OpenAI
mkdir -p userdata
echo '{"openai-key": "sk-..."}' > userdata/config.json

python main.py
```

### Конфигурация (`userdata/config.json`)

```json
{
  "openai-key": "sk-ваш-ключ",
  "openai-base-url": "https://api.openai.com/v1"
}
```

---

## Структура проекта

```
openedu-solution/
├── main.py                  # Точка входа (интерактивное меню)
├── run_course.py            # Запуск на конкретный курс
│
├── automation/
│   ├── autosolver.py        # Основной решатель
│   └── openedu_processor.py # Абстрактный процессор курса
│
├── openedu/
│   ├── api.py               # HTTP-клиент OpenEdu
│   ├── openedu.py           # Сервисный слой
│   ├── oed_parser.py        # Парсер HTML страниц курса
│   └── questions/           # Типы вопросов (choice, fill, match, ...)
│
├── solvers/
│   ├── openai_solver.py     # Решатель через OpenAI API
│   ├── mistral_solver.py    # Решатель через Mistral
│   ├── llm_solver.py        # Базовый LLM-решатель с кэшем
│   └── abstract_solver.py   # Интерфейс решателя
│
├── fix_wrong.py             # Исправление неверных ответов (с GPT-4o vision)
├── fix_fresh.py             # Исправление через свежий HTML (без кэша)
├── fix_zadanie.py           # Решение заданий из кэша
│
└── auth_providers/
    └── urfu.py              # Авторизация через UrFU SSO
```

---

## Использование

### Интерактивный режим

```bash
python main.py
```

Меню:
1. **Решить через нейросеть** — решает весь курс через LLM
2. **Решить из файла** — использует сохранённые ответы
3. **Сохранить решение в файл** — дамп правильных ответов
4. **По ссылке** — решить конкретный раздел по URL

### Запуск на конкретный курс

```python
# run_course.py
from automation.autosolver import OpenEduAutoSolver
from solvers.openai_solver import GenericOpenAISolver
from images.image_describer import DummyDescriber

app = OpenEduAutoSolver(GenericOpenAISolver(), DummyDescriber())
app.process_course("urfu+COURSENAME+spring_2026")
```

### Исправление неверных ответов

```bash
# Исправить конкретные вопросы (GPT-4o + vision для изображений)
python fix_wrong.py

# Исправить через свежий HTML, минуя кэш
python fix_fresh.py
```

---

## Технические детали

### Как работает решатель

1. Авторизация через куки (сохраняются в `userdata/cookies.json`)
2. Обход структуры курса: главы → секции → вертикали → задания
3. Для каждого задания:
   - Парсинг HTML → объект `Question`
   - Формирование промпта и запрос к LLM
   - Ответ кэшируется в `userdata/llm_cache.json`
   - Отправка ответа через `problem_check` API

### Обход кэша HTML

OpenEdu кэширует HTML страницы (включая состояние ответов). Для получения актуального состояния:

```python
# Напрямую через session, минуя api_storage.cache
html = app.app._api.session.get(f'https://courses.openedu.ru/xblock/{block_id}').text
```

### Формат ID задания

```
block-v1:{org}+{course}+{session}+type@problem+block@{hash}
input_{hash}_{sub_question_num}_1
```

---

## Зависимости

```
beautifulsoup4  — парсинг HTML
requests        — HTTP-клиент
openai          — OpenAI API (GPT-4o)
pydantic        — валидация данных
fuzzywuzzy      — нечёткое сопоставление текста
```

---

## Лицензия

MIT — используй, модифицируй, распространяй.

---

> **Дисклеймер:** Инструмент создан в образовательных целях. Использование на курсах с прокторингом или строгими академическими правилами — на ваш страх и риск.
