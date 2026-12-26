# game-re-skills

[English](README.md) | [Русский](README.ru.md)

[![CI](https://github.com/juzorei/game-re-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/juzorei/game-re-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/github/license/juzorei/game-re-skills)](LICENSE)
[![Release](https://img.shields.io/github/v/release/juzorei/game-re-skills)](https://github.com/juzorei/game-re-skills/releases)

**110 скиллов для ИИ-агентов по реверсу игр, программ и форматов файлов, а также анализу записей с устройств.** Прочитать состояние объектов и показатели памяти в отладочной сборке, сравнить сохранения и реплеи, найти потерянную ссылку на ресурс или разобраться в конфликте модов. Каждый скилл требует обосновать вывод: показать диапазон байтов, строки журнала или результат воспроизводимой проверки.

```bash
npx skills add juzorei/game-re-skills
```

Подходит для Claude Code, Codex, Cursor, ZCode и других агентов с поддержкой скиллов. [Другие способы установки](#установка) · [Рамки применения](#рамки)

**[Скачать автономный каталог](https://github.com/juzorei/game-re-skills/raw/refs/heads/main/docs/index.html)** · [Данные в JSON](docs/catalog.json) · [Ручная установка](INSTALL)

Сохрани `index.html` и открой в браузере. Ищи на русском и английском, оставь только 68 скиллов с утилитами на Python или выбери один из 16 тематических наборов. В карточке есть входные данные, результат, ограничения, пример запроса и команда установки одного скилла. Попробуй «Какие байты изменились?» и включи «Контроль»: на карте видно, почему из четырёх отличий остаются три кандидата. Пример встроен в страницу, сервер не нужен.

## С чего начать

- **«Мод не загружается».** Начни с `game-log-triage`. Если не хватает зависимости, переходи к `mod-load-order`. Если игра запускается, но показывает чужую текстуру, сравни пути через `mod-file-conflicts`.
- **«Есть три файла, но нет описания формата».** Найди границы блоков через `chunked-file-map`, определи размер записи через `binary-record-layout`, а ссылки на названия проверь через `string-table-analysis`. Оставь один файл для независимой проверки.
- **«После патча игра дёргается».** Сравни замеры времени кадра в одинаковых условиях через `frame-time-regression`. Если расходится сама симуляция, пригодится `replay-desync`.
- **«Какие байты изменились, когда я подобрал предмет?»** Проверь заголовок через `binary-format-identification`. Сравни результат действия с контрольной выгрузкой через `binary-change-map`. В [примере](skills/binary-change-map/SKILL.md) байт по смещению 2 меняется и без действия. Остальные три изменившихся байта — кандидаты, а не доказательство. Проверь гипотезу о структуре на другой выгрузке и зафиксируй результат через `re-evidence-report`.
- **«Библиотека в пакете есть. Почему после обновления всё сломалось?»** Сверь архитектуру в `native-binary-inventory` и зависимости в `native-dependency-analysis`. Если имена совпадают, проверь раскладку типов через `abi-compatibility-diff` или публичные сигнатуры .NET через `dotnet-api-diff`. Одного совпадения имён недостаточно.
- **«Память растёт после каждой перезагрузки сцены».** Возьми сопоставимые замеры после прогрева. Для числа и объёма объектов подойдёт `unity-memory-retention`, для времени жизни аллокаций — `unreal-memory-insights`, для слабых ссылок и кеша — `godot-resource-lifetime`. Сравни с контрольной серией, прежде чем называть рост утечкой.
- **«Новая версия открыла сохранение. Все ли данные на месте?»** Сначала через `schema-evolution-analysis` проверь, какая версия программы читает какую схему. Затем сверь данные через `savegame-migration-validation`: даже при успешной загрузке могут пропасть предметы или остаться ссылки на несуществующие записи.
- **«Датчик показывает странные значения».** Проверь шкалу времени через `logic-analyzer-traces`, расшифрованные транзакции через `serial-bus-analysis`, а поля из документации через `hardware-register-map`. Для перевода в физические единицы используй `sensor-data-calibration` и оставь независимый замер для проверки.

## Скиллы

### Сохранения и форматы данных

| Скилл | Когда нужен |
|---|---|
| [savegame-diff](skills/savegame-diff) | Сравнить два JSON-сохранения с контрольным сохранением без действий и отделить игровые изменения от фоновых. |
| [binary-record-layout](skills/binary-record-layout) | Определить размер записи, порядок байтов и поля таблицы. Проверить гипотезу на отдельной записи. |
| [chunked-file-map](skills/chunked-file-map) | Составить карту блоков файла с заголовками, границами данных, выравниванием и промежутками. |
| [string-table-analysis](skills/string-table-analysis) | Сопоставить ID со строками, определить единицы длины и отличить неверное смещение от отсутствующего ID. |

### Ресурсы движков и локализация

| Скилл | Когда нужен |
|---|---|
| [unity-yaml-references](skills/unity-yaml-references) | Найти причину потери скрипта, материала или спрайта в Unity по GUID и локальному `fileID`. |
| [unreal-asset-dependencies](skills/unreal-asset-dependencies) | Проследить путь пакета Unreal от графа зависимостей до списков подготовки и упаковки сборки. |
| [godot-scene-references](skills/godot-scene-references) | Найти битые ссылки в `.tscn` и `.tres`, несовпадение регистра путей и устаревшие UID. |
| [localization-audit](skills/localization-audit) | Найти пропуски перевода, ошибки в плейсхолдерах и формах числа, подстановку другого языка. |

### Моды и диагностика запуска

| Скилл | Когда нужен |
|---|---|
| [mod-file-conflicts](skills/mod-file-conflicts) | Найти моды, которые поставляют один и тот же файл, и проверить, известен ли приоритет. |
| [mod-load-order](skills/mod-load-order) | Отличить нехватку зависимостей от цикла и проверить допустимый порядок загрузки. |
| [game-log-triage](skills/game-log-triage) | Найти в журнале первую подтверждённую причину сбоя и показать, какие строки связывают её с симптомом. |

### Реплеи, производительность и карты

| Скилл | Когда нужен |
|---|---|
| [replay-desync](skills/replay-desync) | Найти первое наблюдаемое расхождение на общих тиках, не приняв пропуск записи за рассинхронизацию. |
| [frame-time-regression](skills/frame-time-regression) | Сравнить медиану, p95, p99 и долю кадров сверх бюджета по двум сопоставимым CSV. |
| [coordinate-system-calibration](skills/coordinate-system-calibration) | Пересчитать мировые координаты в координаты карты и измерить погрешность на независимых ориентирах. |

### Состояние объектов и память во время игры

| Скилл | Когда нужен |
|---|---|
| [unity-runtime-memory](skills/unity-runtime-memory) | Прочитать состояние GameObject на C# и отличить используемую память Unity от зарезервированной. |
| [unreal-runtime-memory](skills/unreal-runtime-memory) | Прочитать состояние Actor в UE5 на C++ и сопоставить его с физической памятью всего процесса. |
| [godot-runtime-memory](skills/godot-runtime-memory) | Снять показатели Node3D, памяти и количества узлов в дереве и вне его при смене сцены. |
| [runtime-snapshot-diff](skills/runtime-snapshot-diff) | Сравнить два JSON-снимка одной сессии по ID объектов, значениям полей и счётчикам памяти в байтах. |

**Объект исчез или движок оставил память в резерве?** Используй шаблон своего движка в отладочной сборке и сравни два снимка через `runtime-snapshot-diff`. Шаблонам нужны ссылки на объекты из самого проекта. Отсутствующий замер не равен нулю, а рост памяти всего процесса не показывает размер отдельного объекта.

### Бинарные форматы

| Скилл | Когда нужен |
|---|---|
| [binary-format-identification](skills/binary-format-identification) | Распознать заголовки PNG, GIF, WAVE и SQLite по сигнатурам, полям и границам файла, не полагаясь на расширение. |
| [binary-change-map](skills/binary-change-map) | Сравнить байты двух файлов по одинаковым смещениям, отметить пересечения с контрольными изменениями и отдельно показать непарные хвосты. |
| [binary-bitfield-layout](skills/binary-bitfield-layout) | Разобрать числовые поля в заданном отрезке байтов и проверить порядок байтов, нумерацию битов и возможное заполнение по ручным эталонам. |
| [kaitai-schema-contract](skills/kaitai-schema-contract) | Описать записи переменной длины в ограниченной секции Kaitai Struct и проверить схему на корректных и повреждённых выгрузках. |
| [binary-roundtrip-validation](skills/binary-roundtrip-validation) | Проверить, сохранились ли значения полей, точные байты и неизвестные участки после повторной сериализации выгрузки. |

### Структурированные данные и связи

| Скилл | Когда нужен |
|---|---|
| [sqlite-save-inspector](skills/sqlite-save-inspector) | Получить список таблиц в офлайн-снимке сохранения SQLite и отдельно проверить целостность базы и внешние ключи. |
| [protobuf-wire-analysis](skills/protobuf-wire-analysis) | Разметить номера полей, типы wire и границы байтов в учебном примере Protobuf, не угадывая содержимое полей LEN. |
| [data-relationship-mapping](skills/data-relationship-mapping) | Проверить предполагаемую связь двух CSV-таблиц, подсчитав повторы ключей, неоднозначные совпадения и ссылки без цели. |

### Эксперименты и спецификации

| Скилл | Когда нужен |
|---|---|
| [re-experiment-design](skills/re-experiment-design) | Спланировать офлайн-эксперимент с контролями, различить конкурирующие гипотезы и проверить прогноз в новом прогоне. |
| [re-evidence-report](skills/re-evidence-report) | Проверить обоснование выводов и отделить независимые проверки от открытых вопросов. |
| [behavior-state-machine](skills/behavior-state-machine) | Подсчитать наблюдаемые переходы состояний в офлайн-CSV и отметить противоречивые исходы, не соединяя наблюдения через пропуски. |
| [clean-room-behavior-spec](skills/clean-room-behavior-spec) | Составить функциональную спецификацию совместимости по открытой документации и синтетическим наблюдениям, разделив роли и задав приёмочные примеры. |

### Сборки и совместимость

| Скилл | Когда нужен |
|---|---|
| [native-binary-inventory](skills/native-binary-inventory) | Сверить тип, разрядность и архитектуру библиотек PE, ELF и Mach-O в локальных сборках с целевой платформой. |
| [native-dependency-analysis](skills/native-dependency-analysis) | Сверить список нативных зависимостей с составом пакета и отличить пропущенные библиотеки от непроверенных системных. |
| [abi-compatibility-diff](skills/abi-compatibility-diff) | Сравнить ABI двух версий ELF-библиотеки и на контрольном изменении типа проверить, что действительно видит abidiff. |
| [debug-symbol-resolution](skills/debug-symbol-resolution) | Сверить идентификаторы сборки и восстановить сохранённый стек ELF по локальным символам, сохранив встроенные и неразрешённые кадры. |
| [ghidra-version-review](skills/ghidra-version-review) | Сверить предоставленные соответствия версий Ghidra с тестами автора и отложить неоднозначные или конфликтующие аннотации. |
| [decompiler-output-review](skills/decompiler-output-review) | Проверить учебный псевдокод по исходным тестам и раздельно оценить трактовки типов и граничных условий. |
| [cpp-object-layout](skills/cpp-object-layout) | Определить выравнивание и шаг структуры C++ по отчёту своего компилятора и сопоставить их с независимым форматом файла. |
| [calling-convention-analysis](skills/calling-convention-analysis) | Сверить сигнатуру простой библиотеки и предоставленные отчёты компилятора обеих сторон вызова с документированным ABI платформы. |
| [compiler-artifact-analysis](skills/compiler-artifact-analysis) | Сравнить контрольные сборки одного своего исходника и отделить измеренный эффект настройки компилятора от фонового разброса. |
| [reproducible-build-diff](skills/reproducible-build-diff) | Сравнить два инвентаря сборок по путям, хешам и метаданным, отделив пропавшие файлы от изменений содержимого или времени. |

### Управляемые библиотеки

| Скилл | Когда нужен |
|---|---|
| [dotnet-assembly-analysis](skills/dotnet-assembly-analysis) | Проследить базовые типы по метаданным .NET и сверить ссылки на сборки с составом локальной поставки. |
| [dotnet-api-diff](skills/dotnet-api-diff) | Сравнить выгрузки канонических сигнатур публичного API .NET, сохранив различия между перегрузками, добавлениями и удалениями. |

### Память и время жизни ресурсов

| Скилл | Когда нужен |
|---|---|
| [unity-memory-retention](skills/unity-memory-retention) | Сравнить число и объём живых объектов Unity после повторных возвратов и в контрольной серии после прогрева, отличив продолжающийся рост от плато. |
| [unity-addressables-analysis](skills/unity-addressables-analysis) | Найти неявные зависимости, попавшие в несколько бандлов Unity Addressables, и сверить их размеры по выгрузке одной сборки. |
| [unreal-memory-insights](skills/unreal-memory-insights) | Сопоставить интервалы жизни аллокаций из UE5 Memory Insights при возвратах на карту и отделить оставшиеся блоки от временных выделений и изменений в контроле. |
| [godot-resource-lifetime](skills/godot-resource-lifetime) | По выгрузкам слабых ссылок и состояния кеша Godot после возвратов в сцену отличить живые копии Resource от закешированного источника. |

### Рендеринг и модели

| Скилл | Когда нужен |
|---|---|
| [renderdoc-frame-analysis](skills/renderdoc-frame-analysis) | Сопоставить изменения цвета пикселя с экспортированным состоянием конвейера RenderDoc в кадре своего приложения. |
| [shader-interface-analysis](skills/shader-interface-analysis) | Сверить выходы вершинного и входы фрагментного шейдера Vulkan по расположению, компоненту и типу в таблице рефлексии. |
| [mesh-format-analysis](skills/mesh-format-analysis) | Проверить шаг вершин, смещение позиции и индексы в экспортированных буферах меша и сравнить границы всей геометрии и выбранных треугольников. |
| [gltf-animation-analysis](skills/gltf-animation-analysis) | Проверить времена ключей и число выходных элементов декодированной анимации glTF с учётом касательных и весов морфинга. |

### Платформы и байткод

| Скилл | Когда нужен |
|---|---|
| [java-classfile-analysis](skills/java-classfile-analysis) | По листингам javap определите, какой класс выбирается из multi-release JAR, и сверьте дескрипторы вызовов и поведение в разных версиях Java. |
| [android-apk-comparison](skills/android-apk-comparison) | Сравните состав APK по путям и ABI, отделив изменение размера пакета в байтах от оценки объёма скачивания. |
| [android-stacktrace-analysis](skills/android-stacktrace-analysis) | Сверьте стек релизной Android-сборки с её картой R8 и отличите место возникновения исключения от обёрток и неоднозначных совпадений. |
| [python-bytecode-analysis](skills/python-bytecode-analysis) | По листингам dis для точной версии Python проследите переходы, изменения стека и граничные случаи без загрузки байткода. |
| [wasm-module-analysis](skills/wasm-module-analysis) | По нормализованным таблицам двух сборок WebAssembly сопоставьте индексы функций и сравните сигнатуры импортов и экспортов. |

### Сериализация и миграция

| Скилл | Когда нужен |
|---|---|
| [serialization-format-analysis](skills/serialization-format-analysis) | Различить JSON, CBOR, MessagePack и поля фиксированной ширины по контрольным значениям, границам байтов и единицам измерения. |
| [schema-evolution-analysis](skills/schema-evolution-analysis) | Проверить совместимость двух версий схемы в обоих направлениях на контрпримерах с новыми полями, диапазонами, вариантами перечислений и единицами измерения. |
| [savegame-migration-validation](skills/savegame-migration-validation) | Проверить миграцию выгруженного инвентаря по карте идентификаторов, ссылкам слотов, количеству в каждой стопке и итогам по типам предметов. |
| [variable-length-records](skills/variable-length-records) | Проверить границы записей переменной длины, учёт заголовка и различие между числом байтов и кодовых точек UTF-8. |

### Старые форматы и раскладка данных

| Скилл | Когда нужен |
|---|---|
| [binary-endianness-analysis](skills/binary-endianness-analysis) | Проверить порядок байтов по известным числам и независимым контрольным пробам, не скрывая неоднозначность или противоречия. |
| [binary-structure-visualizer](skills/binary-structure-visualizer) | Построить текстовую карту заданных диапазонов байтов, показать пробелы, пересечения и участвующие секции. |
| [compression-format-analysis](skills/compression-format-analysis) | Проверить оболочку и целостность небольшого потока gzip или zlib с ограничениями на вход и выход без распаковки на диск. |
| [legacy-format-migration](skills/legacy-format-migration) | Сверить перенос записей из старой кодировки с независимыми эталонами и выявить потерю символов или переполнение полей длины. |

### Устройства и сохранённые сигналы

| Скилл | Когда нужен |
|---|---|
| [usb-hid-report-analysis](skills/usb-hid-report-analysis) | Сверить длину, идентификатор и биты заполнения в сохранённых HID-отчётах своего учебного геймпада. |
| [logic-analyzer-traces](skills/logic-analyzer-traces) | Измерить полные импульсы и периоды между нарастающими фронтами в сохранённой трассе с учётом частоты дискретизации. |
| [serial-bus-analysis](skills/serial-bus-analysis) | Сверить готовые CSV-выгрузки I2C и SPI своего датчика с документацией: границы транзакций, подтверждения и порядок байтов. |
| [sensor-data-calibration](skills/sensor-data-calibration) | Оценить коэффициент и смещение по сохранённым измерениям датчика и проверить ошибку на независимой выборке. |
| [hardware-register-map](skills/hardware-register-map) | Проверить маски полей, флаги состояния и знаковые показания по документации и сохранённым примерам учебного датчика. |

### Бинарные контейнеры и адресация

| Скилл | Когда нужен |
|---|---|
| [riff-wave-chunks](skills/riff-wave-chunks) | Разметить чанки PCM WAVE, отделить выравнивание от звука и сверить число кадров с границами RIFF. |
| [png-chunk-layout](skills/png-chunk-layout) | Проверить границы чанков PNG, палитру, непрерывность IDAT и CRC без декодирования пикселей. |
| [ogg-opus-timing](skills/ogg-opus-timing) | Сверить гранулы Ogg Opus с длительностью пакетов, начальным пропуском и конечной обрезкой на частоте 48 кГц. |
| [zip-entry-inventory](skills/zip-entry-inventory) | Составить список записей ZIP по индексу каталога и сверить имена, размеры и локальные диапазоны без распаковки. |
| [binary-offset-tables](skills/binary-offset-tables) | Восстановить диапазоны по относительным смещениям и конечной границе, сохранив общие ссылки и порядок индексов. |
| [binary-alignment-inference](skills/binary-alignment-inference) | Проверить выравнивание относительно файла и секции по измеренным промежуткам и контрольным началам заголовков. |
| [fixed-point-calibration](skills/fixed-point-calibration) | Определить знаковость и число дробных битов по выгруженным словам и точно проверить контрольные измерения. |
| [binary-string-pools](skills/binary-string-pools) | Различить одинаковые записи, повторные ссылки и общие суффиксы UTF-8 и посчитать уникальные байты пула. |

### Сборки движков и данные сцен

| Скилл | Когда нужен |
|---|---|
| [unity-build-report](skills/unity-build-report) | Сопоставить изменение размера сборки Unity по файлам и ролям с итогами BuildReport. |
| [unity-prefab-overrides](skills/unity-prefab-overrides) | Проследить переопределения свойств префаба Unity по вариантам и экземпляру сцены, включая сброс ссылок. |
| [unity-asset-import-settings](skills/unity-asset-import-settings) | Сравнить настройки импорта текстур Unity по GUID и платформе, отделив активные переопределения от неактивных. |
| [unreal-cook-comparison](skills/unreal-cook-comparison) | Сравнить размеры пакетов и назначения чанков двух сборок Unreal без повторного подсчёта пакетов. |
| [unreal-data-table-migration](skills/unreal-data-table-migration) | Проверить миграцию CSV-таблиц Unreal DataTable на пропавшие строки, неоднозначные переименования и изменения ячеек. |
| [godot-export-remaps](skills/godot-export-remaps) | Проверить файлы перенаправлений Godot и целевые ресурсы по списку экспорта с учётом регистра. |
| [godot-signal-connections](skills/godot-signal-connections) | Проверить сохранённые связи сигналов Godot на устаревшие пути узлов, отсутствующие методы и повторы. |
| [tiled-gid-mapping](skills/tiled-gid-mapping) | Разобрать глобальные идентификаторы тайлов Tiled на флаги преобразований и локальные номера с учётом пропусков. |

### Текстуры, анимация и рендеринг

| Скилл | Когда нужен |
|---|---|
| [dds-mip-layout](skills/dds-mip-layout) | Рассчитать границы mip-уровней DDS по слоям и сверить размер блоков с длиной файла. |
| [ktx2-level-index](skills/ktx2-level-index) | Проверить смещения, физический порядок и длины уровней RGBA8 в KTX 2 без распаковки. |
| [sprite-atlas-bounds](skills/sprite-atlas-bounds) | Различить выход кадра за границы атласа, ошибки обрезки и пересечения спрайтов по JSON. |
| [texture-color-space](skills/texture-color-space) | Сопоставить назначение текстур glTF с форматами представлений RGBA8 и ручным декодированием sRGB. |
| [skin-weight-validation](skills/skin-weight-validation) | Проверить индексы суставов, повторные влияния и суммы весов вершин по всем наборам glTF. |
| [skeleton-retarget-map](skills/skeleton-retarget-map) | Проверить пары костей по сопоставленным предкам двух ригов с учётом пропущенных вспомогательных узлов. |
| [render-pass-dependencies](skills/render-pass-dependencies) | Вывести зависимости RAW, WAR и WAW между проходами рендера и сверить их с графом предшественников. |
| [gpu-timestamp-intervals](skills/gpu-timestamp-intervals) | Рассчитать интервалы меток GPU Vulkan с учётом оборота счётчика, неоднозначности и недоступных запросов. |

### Профилирование и диагностика

| Скилл | Когда нужен |
|---|---|
| [speedscope-profile-analysis](skills/speedscope-profile-analysis) | Разделить собственный и суммарный вес кадров speedscope без повторного учёта рекурсии и слияния имён. |
| [chrome-trace-spans](skills/chrome-trace-spans) | Сопоставить синхронные события Chrome по потокам и отделить сумму вложенных интервалов от покрытия времени. |
| [dotnet-gc-pauses](skills/dotnet-gc-pauses) | Сверить отдельные паузы .NET GC с бюджетом и подсчитать итоги по сборкам мусора и поколениям. |
| [frame-pacing-analysis](skills/frame-pacing-analysis) | Найти чередование длинных и коротких интервалов показа и накопленный сдвиг относительно заданного ритма. |
| [async-load-waterfall](skills/async-load-waterfall) | Разобрать ожидание зависимостей, задержку старта и параллельную работу до готовности загрузки. |
| [crash-bucket-comparison](skills/crash-bucket-comparison) | Сравнить частоту сбоев на 10 000 сессий в двух сборках с одинаковыми правилами группировки. |

### Обмен игровыми данными

| Скилл | Когда нужен |
|---|---|
| [json-lines-events](skills/json-lines-events) | Различить скачки счётчика, поздние события и повторы в JSONL с указанием строк и смещений в байтах. |
| [csv-dialect-check](skills/csv-dialect-check) | Проверить разделители CSV с учётом кавычек и переносов, найти неоднозначность или первую строку неверной ширины. |
| [localization-placeholders](skills/localization-placeholders) | Сопоставить аргументы printf или именованные подстановки в переводе с учётом ширины, точности и повторов. |
| [gettext-catalog-review](skills/gettext-catalog-review) | Проверить контексты GNU gettext PO, пометки fuzzy, устаревшие блоки и индексы множественных форм перед подсчётом переводов. |
| [ini-precedence-analysis](skills/ini-precedence-analysis) | Проследить итоговые значения INI по порядку файлов, сохранив повторные присваивания, различия регистра и явные пустые значения. |
| [tmj-layer-decoding](skills/tmj-layer-decoding) | Разложить массивы и сжатые слои Tiled TMJ по строкам с ограничением распаковки и сохранением координат чанков. |

### Память и восстановление после патчей

| Скилл | Когда нужен |
|---|---|
| [cheat-engine-pointer-chains](skills/cheat-engine-pointer-chains) | Значение видно на экране (здоровье, золото, позиция), нужна цепочка указателей, которая переживает перезапуск. |
| [aob-signatures](skills/aob-signatures) | Адрес меняется каждое обновление и нужна сигнатура, которая не меняется. Или нужно вычислить `[rip+x]` и оффсеты полей из кода. |
| [unreal-sdk-offsets](skills/unreal-sdk-offsets) | Игра на UE4/UE5: найти GObjects, GNames и GWorld, снять SDK через Dumper-7 или UE4SS и дойти до локального игрока. |
| [unity-il2cpp-offsets](skills/unity-il2cpp-offsets) | Игра на Unity IL2CPP: сдампить `GameAssembly.dll` и `global-metadata.dat`, прочитать `dump.cs`, найти статические экземпляры. |
| [external-memory-reader](skills/external-memory-reader) | Оффсеты есть, нужен ридер на Python только для чтения: быстрый, с тестами без запуска игры и без тихих нулей. |
| [game-patch-recovery](skills/game-patch-recovery) | Игра обновилась, и мод, ридер или трейнер сломался. Найти, что сдвинулось, и починить. |

## Попробовать без игры

В каталоге **68 автономных утилит на Python** с синтетическими примерами и тестами. Они только читают локальные файлы. Достаточно Python 3.11+ со стандартной библиотекой, ставить пакеты или запускать игру не нужно. Из корня локальной копии или распакованного [ZIP со скиллами](https://github.com/juzorei/game-re-skills/releases) попробуй сравнить реплеи и снимки состояния:

```bash
python -I skills/replay-desync/scripts/replay_desync.py skills/replay-desync/assets/left.csv skills/replay-desync/assets/right.csv
python -I skills/runtime-snapshot-diff/scripts/runtime_snapshot_diff.py skills/runtime-snapshot-diff/assets/before.json skills/runtime-snapshot-diff/assets/after.json
```

На тике **40** состояния совпадают. Первое наблюдаемое различие — на тике **42** (`A2` и `B2`). В правой записи нет тика **41**, поэтому в отчёте указано `earlier_gap: true`. По этим файлам нельзя доказать, что симуляции разошлись именно на тике 42, а не на 41.

Во втором примере `crate-1.world_y` меняется с `1.5` на `2.5`, а `allocated` увеличивается на 4 096 байт. Для `reserved` разница не вычисляется: второго замера нет. Отчёт не приписывает рост памяти самому объекту.

Ещё три примера: [подбор монеты и контрольное сохранение](skills/savegame-diff/SKILL.md), [пересечение файлов модов](skills/mod-file-conflicts/SKILL.md), [сравнение времени кадров](skills/frame-time-regression/SKILL.md). Каждая утилита выводит JSON при успешном анализе (код `0`, даже если есть различия) или пояснение в stderr при ошибке входных данных (код `2`).

### Как использовать готовые выгрузки

Выбирай режим по программе, которая создала файл, а не только по его расширению. В каждой инструкции указаны поддерживаемые варианты, команда для проверки примера и ограничения выводов.

- Сравни выбранные [потоки PresentMon](skills/frame-time-regression/SKILL.md) или измерь полные импульсы в [цифровой записи Saleae CSV](skills/logic-analyzer-traces/SKILL.md).
- Проверь размещение ресурсов в [Unity Build Layout](skills/unity-addressables-analysis/SKILL.md) или прочитай канал анимации из [glTF и GLB со встроенными буферами](skills/gltf-animation-analysis/SKILL.md).
- Сопоставь [списки файлов APK Analyzer](skills/android-apk-comparison/SKILL.md), [зависимости из отчёта LLVM](skills/native-dependency-analysis/SKILL.md), [декларации .NET PublicAPI](skills/dotnet-api-diff/SKILL.md) или [списки sha256sum](skills/reproducible-build-diff/SKILL.md).
- Посмотри [статистику страниц SQLite](skills/sqlite-save-inspector/SKILL.md) через `--storage` или `--compare`. Для [карты байтов](skills/binary-structure-visualizer/SKILL.md) подойдут отчёты об изменениях, записях переменной длины и полях Protobuf. Для передачи результатов между утилитами есть [семь проверяемых форматов обмена](contracts/README.md).

### Если первого сравнения недостаточно

- **Инвентарь пересортировался?** Добавь `--match-by-id /bag id` в `savegame-diff`, если ключ стабилен и уникален во всех выгрузках. Без этого аргумента элементы сравниваются по позициям. Экспортируй идентификаторы строками или точными целыми: обе утилиты для сохранений и снимков отклоняют дробные числа, если при преобразовании в `float` и обратно значение изменится.
- **Игра зависла, а p99 не изменился?** Добавь `--details` в `frame-time-regression`, чтобы найти худший кадр, время сверх бюджета и серии задержек. В `replay-desync` этот флаг показывает интервалы различий и следующее совпадение выбранного поля, но не доказывает полную синхронизацию.
- **Один мод ставит файл на место каталога другого?** Включи `--hierarchical` в `mod-file-conflicts`, если загрузчик обрабатывает пути как дерево. Проверка не назначает победителя.

## sigtool

[`tools/sigtool`](tools/sigtool) — отдельная офлайн-утилита для работы с памятью и проверки изменений после патчей (Python 3.11+, без внешних зависимостей). В демо используются две синтетические сборки:

```console
$ sigtool demo && cd sigtool-demo
$ sigtool check signatures.toml game-1.0.exe game-1.1.exe
== game-1.0.exe
  ok   GWorld           matches 1  rva 0x1100  rel -> rva 0x3040 (va 0x140003040, offset 0xc40)
  ok   HealthOffset     matches 1  rva 0x1200  read = 0x1a8 (424)
  ok   OldHealthOffset  matches 1  rva 0x1200
== game-1.1.exe
  ok   GWorld           matches 1  rva 0x1180  rel -> rva 0x3040 (va 0x140003040, offset 0xc40)
  ok   HealthOffset     matches 1  rva 0x1200  read = 0x1b0 (432)
  FAIL OldHealthOffset  matches 0
5/6 passed
```

Одно падение в демо ожидаемо: поле здоровья сместилось с `0x1A8` на `0x1B0`, и сигнатура с жёстко заданным смещением перестала совпадать. Команда проверки возвращает код `1`.

## Установка

Через [skills CLI](https://github.com/vercel-labs/skills), для любого поддерживаемого агента:

```bash
npx skills add juzorei/game-re-skills
```

Как плагин Claude Code:

```text
/plugin marketplace add juzorei/game-re-skills
/plugin install game-re-skills@game-re-skills
```

Вручную: скопируй из `skills/` в каталог скиллов агента (`~/.claude/skills/`, `~/.agents/skills/`, `.codex/skills/` и т. д.) **всю папку** нужного скилла. Сохрани примеры, скрипты и справочные материалы рядом с `SKILL.md`. Остальные скиллы устанавливать не обязательно.

Отдельно установи CLI, только если выбранный скилл использует `sigtool`:

```bash
pip install game-re-sigtool
```

## Как проверить выбор скилла и качество ответа

В репозитории **2 200 запросов на русском и английском** и **220 практических заданий**. У каждого скилла 12 целевых запросов, восемь смежных, на которые он не должен срабатывать, и два задания с критериями проверки. Скрипт не вызывает модель. Проверяй отдельно выбор по именам, выбор по описаниям (нужен PyYAML) и автоматическое срабатывание в клиенте.

```bash
python -I scripts/evaluate_routing.py --catalog names > names.json
python -I scripts/evaluate_routing.py --catalog descriptions > descriptions.json
python -I scripts/evaluate_routing.py --split validation --runs 3 > prompts.json
```

Для доработки описаний используй `--split train` (1 320 запросов), а оставшиеся 880 оставь для проверки. Для трёх прогонов из примера запиши независимые решения в копию `decisions.json`. В `choice` укажи имя скилла, `"clarify"` для уточняющего вопроса или `null` для явного отказа от выбора. Непроверенные строки удали. Для подсчёта передай те же параметры:

```bash
python -I scripts/evaluate_routing.py --split validation --runs 3 decisions.json
```

`targets` учитывает точные попадания, `accepted` — ещё и допустимые альтернативы. `near_misses.avoided` показывает, что агент избежал конкретного неверного выбора, но не доказывает, что он нашёл правильный. Уточнения, отказы и пропуски учитываются отдельно в `clarifications`, `abstentions` и `unscored`.

Для проверки **самого ответа** передай агенту только запросы и входные данные из `--tasks`. Эталоны из `--rubric` оставь проверяющему. Команда `--review marks.json` подсчитывает выставленные человеком оценки, а не анализирует свободный текст. См. [пример калибровки карты](skills/coordinate-system-calibration/evals/example.json) и [инструкцию по оценке](CONTRIBUTING.md#evaluating-skills). Эти инструменты репозитория не входят в ZIP со скиллами.

## Ещё из портфеля

Один из серии прицельных наборов «скилл + CLI» одного автора:

- [uitree](https://github.com/juzorei/uitree) — UIA-автоматизация той же десктопной работы
- [harrecon](https://github.com/juzorei/harrecon) — реверс с сетевой стороны
- [skilldoctor](https://github.com/juzorei/skilldoctor) — чистота установленного набора скиллов

Остальные — в [профиле juzorei](https://github.com/juzorei?tab=repositories).

## Рамки

Скиллы предназначены для одиночных и офлайн-игр, моддинга, совместимости, исследований и собственных приватных серверов. Они не помогают обходить античит, скрываться от детекта или читерить в онлайн-мультиплеере, и агент прямо об этом скажет. Подробнее в [SCOPE.md](SCOPE.md).

## Как помочь

Самое ценное — поправки от тех, кто сталкивался с этим на реальных играх: другая раскладка структуры на какой-то версии движка, изменившийся флаг утилиты, шаг, который не сработал. Подробнее в [CONTRIBUTING.md](CONTRIBUTING.md).

Лицензия MIT.
