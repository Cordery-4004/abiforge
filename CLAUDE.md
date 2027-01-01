# CLAUDE.md — AbiForge (ABINIT Input Generator)

## Що це за проєкт
Локальний веб-інструмент (Streamlit + Jinja2) для генерації, запуску та первинного аналізу розрахунків ABINIT.
Ціль: навчальний/дослідницький конструктор для новачків і швидких DFT-розрахунків (зараз фокус — карбіди перехідних металів: TiC, ZrC, NbC; у перспективі — DOS, convergence, магнетизм/SOC).

## Середовище та команди
- OS: Linux (ноутбук), Python 3.12, віртуальне середовище `.venv`
- Запуск сайту: `source .venv/bin/activate && streamlit run app.py`
- ABINIT: версія 9.10.4, бінарник `abinit` має бути в `PATH`
- Псевдопотенціали: PseudoDojo `.psp8` у теці `pseudos/` + реєстр `pseudos/index.json`
- Результати запусків пишуться в `runs/` (у `.gitignore`, НЕ комітити)
- Git: гілка `main`, remote через SSH (`git@github.com:Cordery-4004/abinit-generator-demo.git`)

## Архітектура (коротко)
- `app.py` — вхідна точка, 6 вкладок (Бланк, Матеріал, Генерація, Convergence, DOS, Історія) + sidebar
- `ui/` — Streamlit-інтерфейс: `intent.py`, `material.py`, `generation.py`, `convergence.py`, `dos.py`, `history.py`, `common.py`
- `utils/` — логіка: `index_search.py`, `renderer.py`, `pseudo_manager.py`, `validator.py`, `runner.py`, `batch_runner.py`, `dos_parser.py`, `run_history.py`, `open_path.py`, `materials.py`
- `presets/materials/*.json` — дані матеріалів (`si`, `ge`, `nacl`, `tic`, `zrc`, `nbc`)
- `templates/*.abi.j2` — універсальні Jinja2-шаблони; `templates/workflows/*.meta.json` — бірки воркфлоу для пошуку за бланком
- `pseudos/index.json` — реєстр псевдо (symbol, filename, url, ecut_hint)

## Правила роботи (важливо)
1. **Мінімалізм.** Ніяких фабрик, баз даних, SQLite, plugin-систем, надмірних абстракцій. Просте рішення краще за "універсальне".
2. **Не ламати існуюче.** Змінюй точково, роби маленькі коміти з чіткими повідомленнями. Перед великими змінами — перевір, що `streamlit run app.py` працює.
3. **Шаблони `.j2` редагуємо обережно** (багаторядковий текст у терміналі через `cat` часто ламається — краще через VS Code).
4. **Фізична коректність понад усе.** Якщо є сумнів у параметрах ABINIT (`occopt`, `tsmear`, `iscf`, `tolwfr`, `ecutsm`, `dilatmx`, `nband`), краще додати явне попередження у валідаторі, ніж тихо згенерувати хибний `.abi`.
5. **Паралельний batch:** обов'язково `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1` (вже є в `runner.py`), використовується `ThreadPoolExecutor`.
6. **Не додавати нові залежності** без крайньої потреби (є `streamlit`, `jinja2`, `pandas`, `altair`, `numpy`, `pytest` за потреби).
7. **Не чіпати** `.venv/`, `runs/`, `__pycache__/`, а також випадкові клони на кшталт `abinit-generator-demo/` (їх треба видаляти, а не комітити).
8. **Мова інтерфейсу/коментарів** — українська; код — стандартний Python.

## Поточні відомі критичні проблеми (з рев'ю Claude — виправити в першу чергу)
1. `presets/materials/nacl.json`: неправильний `rprim` (дає CsCl замість rocksalt). Замінити на FCC `rprim`, як у карбідів: `[[0.0,0.5,0.5],[0.5,0.0,0.5],[0.5,0.5,0.0]]`, залишити `acell` і `xred`.
2. `utils/runner.py`: `scf_unconverged` і `relax_unconverged` фактично не виставляються. Шукати `--- !*ConvergenceWarning` у тексту виводу, `ok = completed and not has_error and not timed_out and not warns`; повертати обидва прапорці. Перевірити тестом `nstep 2` / `ntime 1`.
3. `ecut` у пресетах сильно занизькі відносно PseudoDojo hints (Si~18, Ge~39, NaCl~44, TiC/ZrC/NbC~41–42 Ha). Підняти дефолти або чітко позначати як стартові + рекомендувати convergence-серію.
4. `utils/dos_parser.py`: `parse_fermi_from_abo` бере E_F з SCF (датасет 1), а не з NSCF/DOS. Читати `Fermi energy :` із заголовка файлу `*_DOS`; якщо немає — повертати помилку, а не 0.0.
5. `nband` для DOS: 16 замало для Ge (14 зайнятих зон). Рахувати `nband` з кількості валентних електронів + запас, додати `nbdbuf`; прибрати небезпечний `min_value=4` у UI.
6. `templates/scf_molecule.abi.j2`: воркфлоу непрацездатний (немає `pseudos`/`pp_dirpath`, `znucl` рендериться як `[14]`, зашиті координати). Поки що вимкнути/заблокувати в UI до появи реальних молекулярних пресетів.

## Інші зауваження з рев'ю (друга черга)
- `ui/material.py` імпортує `recommended_ecut` — переконатися, що функція є в `utils/pseudo_manager.py`.
- `ui/convergence.py`: `st.dataframe` не має бути всередині циклу по рядках.
- У `sig` кешу batch додати `toldfe`; еталон `ΔE` вибирати серед успішних за найвищим `ecut`/найгустішою k-сіткою, а не просто "останній".
- `ui/dos.py`: перевіряти непідтримувані intent (наприклад, spin) і викликати `validate_rendered_abi`.
- Завантаження `.psp8`: писати в тимчасовий файл, перевіряти, потім перейменовувати (щоб не лишати битих файлів).
- `README.md`: вирівняти вимоги Python (3.12+ через NumPy) і закрити код-блок.

## Порядок дій для Claude Code
1. Спочатку прочитай `README.md`, `PROJECT_STATE.md`, `app.py` і відповідні `ui/`/`utils/`.
2. Якщо задача велика — спочатку запропонуй короткий план (3–5 пунктів) і список файлів, які зміниш. Дочекайся підтвердження.
3. Після змін:
   - перевір синтаксис/імпорт: `python -m py_compile app.py ui/*.py utils/*.py`
   - якщо можливо, швидкий тест: `streamlit run app.py` (або unit-тест)
   - зроби коміт із чітким повідомленням
4. Не вигадуй нові поля/формати без узгодження; якщо потрібна зміна схеми JSON — попередь і запропонуй міграцію.

## Перший запит від користувача (зазвичай)
> "Виправ критичні пункти з CLAUDE.md по одному. Почни з NaCl і unconverged у runner.py, перевір, закоміть і запуш."