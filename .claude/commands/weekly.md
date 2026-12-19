---
description: Еженедельный цикл — аудит и on-page правки
argument-hint: <client-name | all>
---

Еженедельный цикл для `$ARGUMENTS`.
Если `all` — по очереди для каждой папки в `clients/`, кроме служебных (имя начинается с `_`: `_template`, `_demo-*`).

Для каждого клиента:
1. Субагент `auditor`.
2. Если аудит прошёл успешно — субагент `onpage-optimizer`.
3. Чек-лист: `python modules/seo/scripts/checklist.py auto --client <client>`, затем `python modules/seo/scripts/checklist.py due --client <client>`.
   Пункты из `due` закрывают указанные там агенты. Код выхода 3 — чек-листа у клиента нет: пропустить шаг, самому не создавать.
4. Строки в `clients/<client>/seo/log.md`.

Итог по каждому клиенту: состояние чек-листа (если есть), новых проблем, закрытых проблем, правок в `clients/<client>/seo/changes/pending/`.
При ошибке у клиента — остановить его цикл, сообщить и перейти к следующему.
