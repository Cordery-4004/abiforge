# AbiForge — ABINIT Input Generator

Локальний веб-конструктор (Streamlit + Jinja2) для генерації та швидкого запуску вхідних файлів ABINIT за структурованим бланком (Intent).

## Що вміє зараз

- Бланк Intent: мета (`scf`, `relax`, `dos`, `bands`, `phonon`), періодичність (`periodic`, `isolated`, `slab`), `nspecies`, метал/не-метал, спін.
- Першорівневий пошук воркфлоу за бланком через `templates/workflows/*.meta.json`.
- Матеріали як дані (`presets/materials/*.json`): Si, Ge, NaCl, TiC, ZrC, NbC (`ntypat`, `znucl`, `pseudos`, `natom`, `typat`, `acell`, `rprim`, `xred`, `ecut`, `ngkpt`, `toldfe`, `is_metal`, `occopt`, `tsmear`).
- Універсальні шаблони (`templates/*.abi.j2`):
  - `scf_bulk.abi.j2` — SCF для bulk;
  - `scf_relax_bulk.abi.j2` — SCF + релаксація (`ionmov`, `optcell`, `ecutsm`, `dilatmx`, `getwfk2`);
  - `scf_molecule.abi.j2` — ізольована система (`kptopt 0`);
  - `scf_dos.abi.j2` — SCF + NSCF + DOS (`iscf2 -3`, smearing `prtdos 1` для металів і тетраедри `prtdos 2` для напівпровідників/ізоляторів).
- Псевдопотенціали: `pseudos/index.json` + `utils/pseudo_manager.py` (автоматичний резолв по `znucl`, завантаження відсутніх `.psp8` з PseudoDojo через UI).
- Валідатор (`utils/validator.py`): перевірка `ecut`, `ngkpt`, `len(pseudos) == ntypat`, наявність `occopt/tsmear` для металів.
- Локальний запуск ABINIT з UI (`utils/runner.py`): `subprocess`, таймаут, окремі теки в `runs/`, парсинг `etotal` і `Fermi`.
- Convergence / Batch helper (`utils/batch_runner.py`): серії по `ecut` або `ngkpt`, паралельний запуск через `ProcessPoolExecutor`, таблиця `ΔE (meV/atom)`, графік, ZIP-експорт результатів.
- Перевірені запуски: Si SCF, TiC metallic relax, ZrC/NbC SCF, Si/Ge/TiC DOS.

## Вимоги до середовища

- Python 3.10+ та віртуальне середовище `.venv`.
- Встановлений системний бінарник `abinit` (наприклад, ABINIT 9.10+) у `PATH`.
- Псевдопотенціали PseudoDojo `.psp8` (завантажуються через UI або кладуться в `pseudos/`).

## Структура проєкту

- `app.py` — Streamlit UI.
- `presets/materials/` — JSON-дані матеріалів.
- `templates/*.abi.j2` — універсальні Jinja2-шаблони.
- `templates/workflows/*.meta.json` — бірки воркфлоу для пошуку за бланком.
- `pseudos/` — `.psp8` файли + `index.json`.
- `utils/` — пошук, рендер, псевдо, валідатор, раннер, батч-раннер.
- `runs/` — результати запусків (у `.gitignore`).
- `requirements.txt`, `README.md`.

## Як запустити локально

``` bash
cd ~/Projects/abinit-generator
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py ``` 

Як додати новий матеріал

Поклади JSON у presets/materials/<id>.json з полями: id, title, ntypat, znucl, pseudos, natom, typat, acell, rprim, xred, ecut, ngkpt, toldfe, ntime, is_metal (+ occopt, tsmear для металів). Новий матеріал з’явиться в UI автоматично.
Як додати новий воркфлоу

    Поклади .abi.j2 у templates/.

    Поклади бірку <id>.meta.json у templates/workflows/ з полями id, title, description, goal, periodicity, nspecies, electronic, spin, chain, template, priority.

    Пошук підхопить його без зміни коду.

Псевдопотенціали та ліцензія

Псевдопотенціали лежать у pseudos/, реєстр — pseudos/index.json.
Відсутні файли можна завантажити з PseudoDojo через кнопку в UI.
PseudoDojo pseudopotentials розповсюджуються за ліцензією CC BY 4.0 — див. http://www.pseudo-dojo.org
Подальші кроки

    Парсинг *_DOS файлу та графік DOS у UI.

    Таблиця історії запусків із runs/.

    Потокобезпека: обмеження OMP_NUM_THREADS=1 у запусках.

    Розширення валідатора (optcell/ecutsm/dilatmx, NSCF tolwfr/nband, prtdos2 shiftk).

    Складений ключ псевдо (znucl, xc, relativity) для SOC/FR та LDA/PBE.

    Магнетизм (nsppol, spinat) і SOC (nspinor 2) у шаблонах і схемі.

    Другий рівень конструктора: модулі/слоти + JSON-рецепт.

    Фокус на ТГц-матеріалах (DFPT: фонони, діелектричний відгук, LO-TO).


Поширення та освітній трек (стратегічна ідея)

AbiForge задуманий як інструмент не лише для локальних досліджень, а й як навчальний конструктор для інших фізичних/хімічних факультетів.

Передбачені напрями розвитку:
- **Generator-only режим** (не потребує ABINIT) для лекцій, семінарів і самостійної роботи студентів.
- **Full local runner** (Linux + ABINIT + PseudoDojo псевдо) для лабораторних і дослідницьких задач.
- **Контейнеризація**: Docker / Apptainer (Singularity) для швидкого розгортання без ручного налаштування ABINIT.
- **Пакети матеріалів і воркфлоу** (import/export JSON) для викладачів, які хочуть дати студентам готовий набір задач.
- **Двомовний UI (UA/EN)** та англомовний README/туторіал.
- **Педагогічний шар**: підказки до параметрів (`ecut`, `ngkpt`, `occopt`, `tsmear`, `ecutsm`), типові помилки та міні-приклади.
- **Методичка** для новачків у *ab initio*: від встановлення до першого SCF/relax/DOS.
- **Академічна презентація** (кафедра/PFIMCI) як методичного інструменту; у перспективі — публічний реліз із DOI (Zenodo).