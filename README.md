## Pseudopotentials
Templates expect psp8 files in `pp_dirpath`. Classic ABINIT names:
- Si: `14si.psp8`
- Ge: `32ge.psp8`
- NaCl: `11na.psp8`, `17cl.psp8`

Download from https://www.abinit.org/installation/pseudopotentials
(PseudoDojo files also work; just rename in `presets/materials/*.json` if needed.)

# ABINIT Input Generator

Локальний веб-конструктор (Streamlit + Jinja2) для генерації вхідних файлів ABINIT
за структурованим бланком (Intent): матеріал + сценарій розрахунку.

## Що вміє зараз

- Бланк запиту: мета (`scf`, `relax`, `dos`, `bands`, `phonon`), періодичність
  (`periodic`, `isolated`, `slab`), кількість хімічних видів (`nspecies`),
  метал/не-метал, спін.
- Першорівневий детермінований пошук воркфлоу за бланком (`templates/workflows/*.meta.json`).
- Матеріали як дані (`presets/materials/*.json`): `ntypat`, `znucl`, `pseudos`,
  `natom`, `typat`, `acell`, `rprim`, `xred`, `ecut`, `ngkpt`, `toldfe`.
  Зараз є `Si`, `Ge`, `NaCl`.
- Універсальні Jinja2-шаблони (`templates/*.abi.j2`), які рендерять будь-який
  матеріал із JSON без прив’язки до елемента.
- Менеджер псевдопотенціалів (`utils/pseudo_manager.py` + `pseudos/index.json`):
  автоматично резолвить `znucl` → файли `.psp8` і може завантажувати відсутні
  з PseudoDojo через кнопку в UI.
- Перевірено наскрізно: згенерований `Si SCF` запускається в ABINIT 9.10.4
  без попереджень і завершується `Calculation completed`.

## Структура проєкту

```text
abinit-generator/
├── app.py                     # Streamlit UI
├── presets/materials/         # JSON-дані матеріалів (si, ge, nacl)
├── templates/
│   ├── *.abi.j2               # універсальні Jinja2-шаблони
│   └── workflows/*.meta.json  # бірки воркфлоу для пошуку за бланком
├── pseudos/                   # .psp8 файли + index.json
├── utils/
│   ├── index_search.py        # пошук воркфлоу за бланком
│   ├── renderer.py            # рендер Jinja2
│   ├── pseudo_manager.py      # резолв/завантаження псевдо
│   └── validator.py           # (заготовка під перевірки)
├── requirements.txt
└── README.md


Псевдопотенціали та ліцензія

Псевдопотенціали лежать у pseudos/, реєстр — pseudos/index.json.
Відсутні файли можна завантажити з PseudoDojo через кнопку в UI.
PseudoDojo pseudopotentials розповсюджуються за ліцензією CC BY 4.0 —
див. http://www.pseudo-dojo.org



Як додати новий матеріал

Поклади JSON у presets/materials/<id>.json з полями:
id, title, ntypat, znucl (список), pseudos (список файлів у тому ж
порядку), natom, typat, acell, rprim, xred, ecut, ngkpt,
toldfe, ntime, is_metal. Новий матеріал з’явиться в UI автоматично.
Як додати новий воркфлоу

    Поклади .abi.j2 у templates/.

    Поклади бірку <id>.meta.json у templates/workflows/ з полями:
    id, title, description, goal, periodicity, nspecies,
    electronic, spin, chain, template, priority.

    Пошук підхопить його без зміни коду.



Як запустити локально
bash

cd ~/Projects/abinit-generator
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py

Відкриється http://localhost:8501.

Для перевірки згенерованого .abi в ABINIT:
bash

mkdir -p ~/Projects/abinit-test
cp ~/Downloads/si_scf_bulk.abi ~/Projects/abinit-test/si_scf.abi
cd ~/Projects/abinit-test
abinit si_scf.abi > log 2>&1
grep -iE "etotal|Calculation completed|WARNING" log si_scf.abo | tail -n 30



