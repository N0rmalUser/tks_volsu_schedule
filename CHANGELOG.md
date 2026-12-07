# CHANGELOG


## v2.2.0 (2026-12-07)

### Bug Fixes

- Исправлена ошибка, когда панель работала только на localhost
  ([`5a39dd6`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/5a39dd6ab45440ec47984bc362aac1ef605a80c5))

### Features

- Добавлена адаптация под телефоны
  ([`145df45`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/145df45c83edd3bf812d41b3f13fb04299599998))

- Редизайн панели + добавление последнего использования бота
  ([`1efd501`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/1efd5013f0d6461da2f877329795cc3e6f72a196))


## v2.1.0 (2026-12-06)

### Bug Fixes

- Изменена логика работы с пользователями в логах
  ([`e456c8c`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/e456c8c7406e285fb81e357b679dca72bf2790df))

- Исправлены цвета
  ([`6194b67`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/6194b6766445dce4c2b68eb6cc9a8225a2a4de11))

- Убраны лишние комментарии и добавлен шаблон
  ([`692ebbb`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/692ebbbe761226dab7b75ee675d7bf7c523501cf))

### Features

- Удалён seed, теперь всё настраивается в админке
  ([`2f32a7d`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/2f32a7d5b60ae67bcd9ef9a447241042a2ec7c78))


## v2.0.0 (2026-12-06)

### Bug Fixes

- Исправлен пример .env для лучшей работы с docker compose
  ([`bd3dfb6`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/bd3dfb608af39c82127a5a023b0fcc1048d98116))

### Chores

- Удалены неиспользуемые xlsx-шаблоны
  ([`a9b5cec`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/a9b5cec8d8ce9a8766ac7c00b1fd31424602ad36))

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

### Continuous Integration

- Удалён автодеплой
  ([`2905529`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/2905529d7e53f1df08344e055dd1149dc0f03e71))

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

### Features

- Добавлены бэкенд API и веб-админка
  ([`dabec79`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/dabec79207704fefa2325449639729baf39bd926))

- FastAPI-бэкенд: расписание, справочники, пользователи, метрики и логи; боты TG и VK работают через
  него. - Веб-админка: метрики, логи, пользователи, расписание (загрузка docx, обновление,
  справочники, особые случаи). - Настройки расписания хранятся в БД, начальные данные берутся из
  schedule.json (пример — schedule.example.json). - Защита админки: вход по паролю с подписанной
  cookie, ограничение попыток входа, проверка Origin, заголовки безопасности, проверка загружаемых
  файлов. - Удалён неиспользуемый код и лишние комментарии.

BREAKING CHANGE: schedule.env больше не читается — данные переносятся в schedule.json и загружаются
  в БД сервисом seed. Для админки нужен ADMIN_PASSWORD в .env, боты обращаются к бэкенду по
  BACKEND_URL.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

### Breaking Changes

- Schedule.env больше не читается — данные переносятся в schedule.json и загружаются в БД сервисом
  seed. Для админки нужен ADMIN_PASSWORD в .env, боты обращаются к бэкенду по BACKEND_URL.


## v1.2.0 (2026-12-05)

### Bug Fixes

- Актуализирован README.md
  ([`95b94e2`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/95b94e292de95d2b2170308a180faa2ba4f5aedb))

- Актуализирована версия ruff
  ([`e832b73`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/e832b735025a478cd2539ec852858dbfa9a492e9))

- Добавлена проверка существования в базе данных преподавателей и групп, указанных в конфиге
  ([`7cf1f5f`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/7cf1f5f7dcc59e6b4c64085a369feba4bc197c79))

- Добавлены исключения для отправки сообщений пользователям, заблокировавшим бота
  ([`8128f0b`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/8128f0bbc37caab088f160f73052f84ee5e5390f))

- Добавлены хэндлеры для ранее не отлавливаемых колбэков
  ([`85f0dfc`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/85f0dfc3678a49f0e130b047bb7fc42f98f5edef))

- Исправлен неправильный парсинг групп по-умолчанию для клавиатуры
  ([`df7de7d`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/df7de7d1518d28f74f0f8e2d98e5895d76f35d9b))

- Исправлен неправильный тип данных default id
  ([`31df065`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/31df065cebe33daf1f0314a89b8d08c15b9a4261))

- Исправлен принцип получения текущего дня недели и типа недели в зависимости от её номера в году
  ([`60f4daf`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/60f4dafd1aeeadc4e36d04d923f1e58996a540b9))

- Исправление зависимостей
  ([`d9d5c11`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/d9d5c1135081830021edc2880816946d242677c0))

- Исправление логирования
  ([`adb8f20`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/adb8f2048a5c0cc53fb387ba800ad891bde7009f))

- Исправление логирования
  ([`3cd8e08`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/3cd8e08a9b9eadca69d6b9916c406134453a2d0b))

- Исправлено изменение default id
  ([`f7d2d23`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/f7d2d23dc246da3de89c93be2867d443df2166cd))

- Исправлено неверное название переменной в .env
  ([`2048c05`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/2048c055d50b96679728a52feb17a72d0e171df6))

- Исправлены мелкие недочёты
  ([`bdbfe68`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/bdbfe683cb42ef7001798eb936968069b5997640))

- Исправлены недочёты в мидлварях
  ([`822103a`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/822103a8b5847ae52e03beee256fbbc6872dbe5d))

- Теперь в телеграмм группу можно прислать только файл .docx
  ([`ef849d0`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/ef849d03699707f0bf33b4eb9437112042b8231d))

- Убрано дублирование и мелкие изменения
  ([`948efde`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/948efde7084a0d15ee3d32022cd24e4cd0fa47af))

- Удалена зачистка базы данных перед парсингом нового расписания, теперь сначала проверяется
  правильность нового
  ([`6deda29`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/6deda29048a033f1d6f9a195e6582eab70ce0f39))

- Удалены не использующиеся конструкции
  ([`4bf6825`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/4bf6825f6064c6d1c58bb02f215fe18ec39ecb6d))

- Удалены неиспользующиеся конструкции
  ([`4a6e749`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/4a6e749d25064e77d4466e0884a9da8f82830a14))

- Улучшены/добавлены докстринги
  ([`cd1ac02`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/cd1ac024dd87db03fac30643a1c52747698ff008))

- Упрощён код фильтров
  ([`2f59278`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/2f592783d786e83ae2e3d31f081a3f8bebfd8e93))

- Фильтр вынесен отдельно
  ([`7e8e05b`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/7e8e05bbac3be3e5cf8af607599603dd2fbd66fc))

### Features

- Добавлен выбор преподавателя и группы по-умолчанию в vk
  ([`40dee78`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/40dee78f163fd578f88e5a52927f8efe65ef458e))

- Добавлена смена роли пользователя в vk
  ([`ec12971`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/ec129714e7349d60e53e602bc85b0317adce7b83))


## v1.1.1 (2026-10-29)

### Bug Fixes

- Исправлен деплой токен
  ([`684af76`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/684af761b8dee683151e0e6c36d905d86bb1536a))


## v1.1.0 (2026-10-29)

### Features

- Добавлен автодеплой
  ([`38c72d8`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/38c72d8cf36ec1d36c2aeba39c9eb8a48ae7dfc1))


## v1.0.0 (2026-10-29)

### Bug Fixes

- Вынес функцию из схем
  ([`3c7698f`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/3c7698f5a481abebc677fa913864cdcd6f32d9c7))

- Добавил исключения в гит
  ([`9509aac`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/9509aacf3cc93925d59e78f28c27827c7a08fa1d))

- Добавлены исключения в докер
  ([`74a325a`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/74a325a0239900de06a6df8917ee283e5714d6be))

- Исправлен импорт данных клавиатуры
  ([`361c493`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/361c4935d8e008fa4a2ee35e13dc26de48969d93))

- Исправлена ошибка автоматического запуска парсера расписания
  ([`b8078c7`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/b8078c77e956532b1252cb6ff77f3fd72e876808))

- Исправлены импорты
  ([`7d74b2f`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/7d74b2f7a4656f0bfe1443feeaf0e1f9447a5158))

- Обновлены версии зависимостей и созданы группы зависимостей
  ([`b334ee2`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/b334ee2628854802200182650f2fd0f0de1e18d2))

- Файл seed перенесён в свою директорию
  ([`30cb96a`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/30cb96a975841ee1c238e3d928f69dc321c8f6a9))

- Файл обновления расписания вынесен в common
  ([`fcba141`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/fcba1410bca3bb0f5282849f290e35b04216340c))

### Features

- Вынес обновление расписания в отдельный файл
  ([`154058b`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/154058be37eb25a4b5324ad66e9fab61864766b9))

- Добавлены автоматические обновления расписания колледжа 3 раза в сутки
  ([`db14e7a`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/db14e7ab020da60a039d8f717b8b5806ecba035f))

- Обновление контейнеров
  ([`d4b7d82`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/d4b7d828f0ec4316bb7c6b0e8a2a92ed2cc5c443))


## v0.1.4 (2026-10-06)

### Bug Fixes

- Сделал парсинг только для Университетского Колледжа
  ([`e6692b8`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/e6692b84d9df3072892e68ce087c6cdbd06f5e55))


## v0.1.3 (2026-09-29)

### Bug Fixes

- Починил название аудиторий в колледже
  ([`4986fc5`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/4986fc5304b45f770001d9b7fad89b4469d0005d))


## v0.1.2 (2026-09-23)


## v0.1.1 (2026-09-23)

### Bug Fixes

- Добавил aiohttp
  ([`420ffe1`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/420ffe1b37db886f30a54e16c2a88e9326512d3b))

- Добавил выгрузку всего расписания через EVERY
  ([`5097a4f`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/5097a4f2693ff36cac540b180f11deec9ce29860))

- Обновил так называемый гайдик
  ([`b22c29e`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/b22c29ed5f691cfdb4926630c6ed73d4bfd52a5d))


## v0.1.0 (2026-09-22)

### Bug Fixes

- Попробовал мастер ветку поменять
  ([`fe8c570`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/fe8c570a5139d3ad50ee5f33043d402b45dcde1a))

### Features

- Uv sync
  ([`070ae03`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/070ae03dde0faacd08a5b219b578535e49c23c2c))

- Добавил автоматическую смену версий
  ([`de63b46`](https://github.com/N0rmalUser/tks_volsu_schedule/commit/de63b4696c8ddaad34a7f68a8db61ed61c6e37b0))
