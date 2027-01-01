# AbiForge — архітектура

Складено за читанням коду, без запуску.

## Потік даних
```
Бланк (ui/intent) ──> search() по templates/workflows/*.meta.json ──> воркфлоу
Матеріал (ui/material) ──> JSON + псевдо + validate_config ──> context
воркфлоу + context ──> render_template (Jinja2) ──> .abi
.abi ──> run_abinit_local ──> runs/<час>_<матеріал>_<воркфлоу>_<id>/
runs/ ──> dos_parser (графік DOS), run_history (таблиця)
```

`app.py` на кожній взаємодії виконує всі 6 вкладок зверху вниз.
Між вкладками передаються два словники: `intent_state` і `mat_state`.

## Модулі
| Файл | Що робить | Від чого залежить |
|---|---|---|
| `ui/intent.py` | бланк, вибір воркфлоу | `index_search` |
| `ui/material.py` | параметри, псевдо, `context` | `pseudo_manager`, `validator` |
| `ui/generation.py` | вкладка 3: генерація та запуск | `renderer`, `runner`, `validator` |
| `ui/convergence.py` | серії по ecut/ngkpt (завжди `scf_bulk`) | `renderer`, `batch_runner` |
| `ui/dos.py` | вкладка 5: SCF+DOS (завжди `scf_dos`) і графік | `renderer`, `runner`, `dos_parser` |
| `ui/history.py` | список запусків | `run_history`, `open_path` |
| `ui/common.py` | правила блокування кнопок | — |
| `utils/materials.py` | читає `presets/materials/*.json` | — |
| `utils/index_search.py` | оцінює воркфлоу за бланком | meta.json |
| `utils/pseudo_manager.py` | псевдо за `znucl`, завантаження, ecut hint | `pseudos/index.json` |
| `utils/runner.py` | запуск ABINIT, розбір результату | `abinit` у PATH |
| `utils/batch_runner.py` | паралельні запуски (потоки), ZIP | `runner` |

## Стан між перезапусками скрипту (`st.session_state`)
- `batch` — результати серії з підписом параметрів;
- `dos_last_dir` — тека останнього DOS-запуску;
- `dos_run_select` — вибраний запуск (його змінює і вкладка «Історія»).

## Що варто пам'ятати при змінах
- Блокування різне: вкладки 3 і 4 використовують `is_blocked` (враховує бланк і спін), вкладка 5 — тільки помилки матеріалу.
- «Успішність» визначається у двох місцях по-різному: `runner.py` (враховує збіжність) і `run_history.py` (лише `Calculation completed`).
- `occopt`/`tsmear` беруться з JSON матеріалу, а не з галочки «Метал».
