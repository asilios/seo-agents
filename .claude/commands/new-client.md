---
description: Подключить нового клиента — чек-лист, аудит, ядро, правки, площадки, базовая точка
argument-hint: <client-name>
---

Подключаем клиента `$ARGUMENTS`.

1. Если папки `clients/$ARGUMENTS/` нет — скопируй `clients/_template/` в `clients/$ARGUMENTS/`
   и остановись: попроси заполнить `client.yaml` (как минимум name, domain, languages, region, services, key_urls,
   publishing, local_customers, contacts).
2. Если `client.yaml` заполнен — проверь обязательные поля. Пустые — перечисли и остановись.
3. Создай чек-лист: `python modules/seo/scripts/checklist.py init --client $ARGUMENTS`.
   Дальше работа идёт по нему, без отдельных команд от владельца.
4. Субагент `auditor`, затем `python modules/seo/scripts/checklist.py auto --client $ARGUMENTS`.
5. Субагент `keyword-strategist`.
6. Заполни `clients/$ARGUMENTS/seo/baseline.md` по шаблону из файла, только из данных в `clients/$ARGUMENTS/seo/data/`.
   Если baseline.md уже заполнен — не трогай его. Пункт `baseline` в чек-листе — `ok`.
7. Субагент `onpage-optimizer` — правки в `seo/changes/pending/`.
8. Субагент `local-offpage` — площадки, контакты, тексты.
9. `python modules/seo/scripts/checklist.py due --client $ARGUMENTS`. Всё, что ждёт владельца, — в `NEXT.md` клиента.
10. Запиши каждый шаг в `clients/$ARGUMENTS/seo/log.md`.
11. Итог: сколько пунктов чек-листа в порядке и сколько в работе, 5 главных проблем сайта,
    5 приоритетных кластеров, что нужно от владельца.
