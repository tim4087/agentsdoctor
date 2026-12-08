# agentsdoctor

**Доктор для инструкций твоих ИИ-агентов: аудит, лечение дублей, гейт CI на расползание.**

![python](https://img.shields.io/badge/python-3.9%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![deps](https://img.shields.io/badge/dependencies-zero-9cf)
![files](https://img.shields.io/badge/size-one%20file-orange)

[English version](README.md)

Каждый ИИ-агент хочет свой файл: `CLAUDE.md`, `AGENTS.md`,
`.cursor/rules/*.mdc`, `.github/copilot-instructions.md`, `GEMINI.md`,
`.windsurf/`, `.clinerules/`… Команды держат дубликаты одних и тех же
инструкций, которые **молча расползаются** — пока Claude не начнёт
следовать правилам, которые Cursor перестал видеть месяцы назад.

**agentsdoctor** проводит аудит, ставит оценку 0-100 и предлагает
каноничное лечение: **один источник правды** ([AGENTS.md][agentsmd],
открытый стандарт) + **тонкие шимы-импорты** там, где инструмент умеет
импортировать (`@AGENTS.md` в Claude Code) + **управляемые копии** там, где
не умеет (Copilot). Колесо не изобретается — используются конвенции,
которые сами инструменты документируют.

```
$ agentsdoctor audit ~/CraftCode
  ✓ AGENTS.md (источник правды)  147 строк
  ✓ CLAUDE.md (Claude Code)      тонкий шим @AGENTS.md
  ✗ copilot-instructions.md      не найден
  ✓ legacy .cursorrules          отсутствует (хорошо)

score: 70/100 (warning)
issues: copilot-missing, low-coverage
next: agentsdoctor sync --tools copilot
```

## Лечение — три команды

```sh
agentsdoctor                    # audit . — диагностика (read-only)
agentsdoctor sync --yes         # записать шимы/копии (по умолчанию dry-run)
agentsdoctor drift --require claude,copilot   # гейт CI: код 1 при расползании
```

Что пишет `sync`:

- **`CLAUDE.md`** — тонкий шим: `@AGENTS.md` (импорт, который Claude Code
  документирует ровно для этого случая). Заметки, специфичные для Claude,
  всё равно помещаются: шим — это ≤ 8 строк вокруг импорта.
- **`.github/copilot-instructions.md`** — управляемая копия AGENTS.md
  (у Copilot нет синтаксиса импортов) с маркером `managed by
  agentsdoctor` — чтобы детектировать расползание.
- Никогда не трогает твои hand-made файлы без `--force`. Ничего не пишет
  без `--yes`.

А `drift` — CI-половина: когда PR правит AGENTS.md и забывает копию для
Copilot, гейт падает.

## Оценка (0-100)

| проверка | очки | смысл |
|---|---:|---|
| AGENTS.md в корне | 40 | источник правды есть (Codex, Cursor, OpenCode читают его нативно) |
| CLAUDE.md — тонкий шим | 20 | импорт вместо дублирования; жирный дубль = риск расползания |
| копия Copilot в синке | 15 | управляемая копия совпадает с AGENTS.md |
| нет legacy `.cursorrules` | 10 | Cursor читает AGENTS.md — legacy-файл это приманка для расползания |
| бонус покрытия | 5 / инструмент, до 15 | GEMINI.md, .cursor/rules, .windsurf, .clinerules, CONVENTIONS.md, .opencode |

80+ healthy · 50-79 warning · ниже 50 critical. `--json` для автоматизации,
`--fail-below N` как гейт CI (семантика как у [gitward][gitward]).

## Почему не просто генерить всё? (vs agentsync/exuno)

Генераторы пересобирают файлы под каждый инструмент из одного источника —
работает, но каждый сгенерированный файл — это копия, которой инструмент
должен владеть вечно. agentsdoctor предпочитает **философию тонких шимов**
там, где экосистема уже умеет импорты:

- шим — 3 строки, читаются одним взглядом и безопасно правятся руками;
- если agentsdoctor исчезнет, шим продолжит работать — это просто файл с
  `@AGENTS.md`-импортом по документации самих инструментов;
- копиями управляем только там, где импортов нет (Copilot), и маркируем их.

Плюс семейные черты: **один файл, ноль зависимостей** (только stdlib,
установка curl-ом), read-only по умолчанию, 53 герметичных теста и
аудит-миндсет со скорингом вместо «сгенерил и молись».

## Установка

```sh
curl -fsSL https://raw.githubusercontent.com/tim4087/agentsdoctor/main/install.sh | bash
```

Требуется python3 ≥ 3.9. Всё.

## Семейство

| инструмент | охраняет |
|---|---|
| [gitward][gitward] | локальные проекты (скоринг git/README/LICENSE/CI, публикация) |
| [nicksonar][nicksonar] | ники по 480+ сайтам (OSINT) |
| **agentsdoctor** | инструкции ИИ-агентов |

## Тесты

53 герметичных теста — чистая файловая система, без сети и git.

```sh
bash tests/run_tests.sh
```

## Лицензия

MIT — см. [LICENSE](LICENSE). Конвенции — из открытого
[стандарта AGENTS.md][agentsmd] и документированных `@`-импортов Claude Code.

[agentsmd]: https://agents.md
[gitward]: https://github.com/tim4087/gitward
[nicksonar]: https://github.com/tim4087/nicksonar
