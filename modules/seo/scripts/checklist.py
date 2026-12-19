"""Чек-лист SEO клиента: каркас modules/seo/checklist.yaml + статусы в clients/<client>/seo/checklist.json.

    python modules/seo/scripts/checklist.py init --client acme     # создать или добавить новые пункты каркаса
    python modules/seo/scripts/checklist.py auto --client acme     # проверить пункты по последнему крауллу и площадкам
    python modules/seo/scripts/checklist.py due  --client acme     # что делать сейчас и кому
    python modules/seo/scripts/checklist.py set  --client acme --id speed --status ok --note "LCP 2,1 с, psi-2026-12-19.json"

Статусы: todo — не проверено, problem — есть проблема, waiting — ждёт владельца, ok — в порядке, na — не нужно.
Рядом пишется checklist.md — та же таблица для чтения. Код выхода 3 — у клиента нет чек-листа.
"""
import argparse
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "CLAUDE.md").exists() and (p / "clients").is_dir())
STATUSES = {"todo": "не проверено", "problem": "проблема", "waiting": "ждёт владельца", "ok": "в порядке", "na": "не нужно"}


def text(value):
    return re.sub(r"[\W_]+", " ", str(value or "").lower()).strip()


def phone(value):
    return re.sub(r"\D", "", str(value or ""))


def site(value):
    return re.sub(r"^(https?://)?(www\.)?", "", str(value or "").strip().lower()).split("/")[0]


def count(parts):
    """[(подпись, число)] → (статус, пояснение)."""
    bad = [f"{name}: {n}" for name, n in parts if n]
    return ("problem", "; ".join(bad)) if bad else ("ok", "проблем не найдено")


def crawl_rules(crawl):
    s = crawl["summary"]
    pages = [p for p in crawl["pages"] if p.get("status") == 200 and "title" in p]
    if not pages:
        return {}  # сайт не открылся: ничего не подтверждаем
    rules = {
        "title": count([("без title", len(s["missing_title"])), ("длиннее 60", len(s["long_title"])),
                        ("повторов", len(s["duplicate_titles"]))]),
        "description": count([("без description", len(s["missing_description"])),
                              ("длиннее 160", len(s["long_description"])),
                              ("повторов", len(s["duplicate_descriptions"]))]),
        "h1": count([("без H1", len(s["no_h1"])), ("несколько H1", len(s["multiple_h1"]))]),
        "alt": count([("картинок без alt", s["images_without_alt_total"])]),
        "internal_links": count([("страниц без входящих ссылок", len(s["orphan_like_pages"]))]),
        "canonical": count([("без canonical", sum(1 for p in pages if not p.get("canonical")))]),
        "errors": count([("4xx/5xx", len(s["status_4xx_5xx"])), ("не открылись", len(s["errors"]))]),
    }
    if s.get("queue_left_unvisited"):
        tail = f" (обход неполный, осталось {s['queue_left_unvisited']} URL)"
        # неполный обход может показать проблему, но не может доказать, что её нет
        rules = {k: (st, note + tail) for k, (st, note) in rules.items() if st == "problem"}
    return rules


def nap_rule(cfg, path):
    if not path.exists():
        return None
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("status") or "").strip() == "live"]
    if not rows:
        return None
    contacts = cfg.get("contacts") or {}
    fields = [("название", "name", text, cfg.get("name")), ("телефон", "phone", phone, contacts.get("phone")),
              ("адрес", "address", text, contacts.get("address")), ("сайт", "site", site, cfg.get("domain"))]
    bad, blank = [], []
    for r in rows:
        for label, key, clean, want in fields:
            if not clean(want):
                continue
            got = clean(r.get(key))
            if not got:
                blank.append(f"{r['platform']}: {label}")
            elif got != clean(want):
                bad.append(f"{r['platform']}: {label} «{r[key]}»")
    if bad:
        return "problem", "расходится — " + "; ".join(bad)
    if blank:
        return "todo", "не записано — " + "; ".join(blank)
    return "ok", f"совпадает на площадках: {len(rows)}"


def master(cfg):
    for block in yaml.safe_load((ROOT / "modules/seo/checklist.yaml").read_text(encoding="utf-8")):
        for item in block["items"]:
            if item.get("only") and not cfg.get(item["only"]):
                continue
            yield {"section": block["section"], **item}


def is_due(item, today):
    if item["status"] in ("todo", "problem"):
        return True
    if item["status"] != "ok" or not item["recheck"]:
        return False
    return (today - dt.date.fromisoformat(item["checked"])).days >= item["recheck"]


def save(base, items):
    (base / "checklist.json").write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out = ["# Чек-лист SEO", "", "> Создаётся скриптом `checklist.py`, вручную не править.", ""]
    section = None
    for i in items:
        if i["section"] != section:
            section = i["section"]
            out += ["", f"## {section}", "", "| Пункт | Статус | Кто | Проверено | Пояснение |", "|---|---|---|---|---|"]
        note = i["note"].replace("|", "/").replace("\n", " ")
        out.append(f"| {i['title']} | {STATUSES[i['status']]} | {i['who']} | {i['checked'] or '—'} | {note} |")
    (base / "checklist.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["init", "auto", "due", "set"])
    ap.add_argument("--client", required=True)
    ap.add_argument("--id")
    ap.add_argument("--status", choices=list(STATUSES))
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    folder = ROOT / "clients" / a.client
    if not (folder / "client.yaml").exists():
        sys.exit(f"Нет clients/{a.client}/client.yaml")
    cfg = yaml.safe_load((folder / "client.yaml").read_text(encoding="utf-8")) or {}
    base, today = folder / "seo", dt.date.today()
    state = base / "checklist.json"

    if a.action == "init":
        old = {i["id"]: i for i in json.loads(state.read_text(encoding="utf-8"))} if state.exists() else {}
        items = []
        for m in master(cfg):
            prev = old.get(m["id"], {})
            items.append({**m, "status": prev.get("status", "todo"), "checked": prev.get("checked", ""),
                          "note": prev.get("note", "")})
        save(base, items)
        print(f"Чек-лист {a.client}: пунктов {len(items)}, новых {sum(i['id'] not in old for i in items)}")
        return

    if not state.exists():
        print(f"У клиента {a.client} нет чек-листа — пропуск (создать: init)")
        sys.exit(3)
    items = json.loads(state.read_text(encoding="utf-8"))

    if a.action == "set":
        if not a.id or not a.status:
            sys.exit("Нужны --id и --status")
        if a.status != "todo" and not a.note.strip():
            sys.exit("Нужен --note: чем подтверждён статус")
        item = next((i for i in items if i["id"] == a.id), None)
        if not item:
            sys.exit(f"Нет пункта {a.id}")
        item.update(status=a.status, checked=today.isoformat(), note=a.note)
        save(base, items)
        print(f"{a.id}: {STATUSES[a.status]}")

    elif a.action == "auto":
        rules = {}  # правило → (статус, пояснение, дата данных)
        crawls = sorted((base / "data").glob("crawl-????-??-??.json"))
        if crawls:
            day = crawls[-1].stem[len("crawl-"):]
            found = crawl_rules(json.loads(crawls[-1].read_text(encoding="utf-8")))
            rules.update({k: (st, f"{note} [{crawls[-1].name}]", day) for k, (st, note) in found.items()})
        else:
            print("Краула нет — пункты по сайту не проверены")
        nap = nap_rule(cfg, base / "offpage" / "platforms.csv")
        if nap:
            rules["nap"] = (*nap, today.isoformat())
        rules["gsc"] = (("ok", "gsc_site заполнен", today.isoformat()) if cfg.get("gsc_site")
                        else ("waiting", "владелец: дать доступ к Search Console", today.isoformat()))
        done = 0
        for i in items:
            rule = rules.get(i.get("auto"))
            if not rule or i["status"] == "na":
                continue
            status, note, day = rule
            if i["status"] == "waiting" and status == "problem":
                status = "waiting"  # проблема известна и уже передана владельцу
            i.update(status=status, note=note, checked=day)
            done += 1
        save(base, items)
        print(f"Проверено автоматически: {done}")

    else:
        todo = [i for i in items if is_due(i, today)]
        for who in dict.fromkeys(i["who"] for i in todo):
            print(f"\n{who}:")
            for i in todo:
                if i["who"] == who:
                    state_name = "пора перепроверить" if i["status"] == "ok" else STATUSES[i["status"]]
                    print(f"  {i['id']} — {i['title']} [{state_name}] {i['note']}".rstrip())
        waiting = [i for i in items if i["status"] == "waiting"]
        if waiting:
            print("\nЖдёт владельца:")
            for i in waiting:
                print(f"  {i['id']} — {i['title']}: {i['note']}")
        ok = sum(i["status"] == "ok" for i in items)
        print(f"\nИтого: в порядке {ok} из {sum(i['status'] != 'na' for i in items)}, в работе {len(todo)}, ждёт владельца {len(waiting)}")


if __name__ == "__main__":
    main()
