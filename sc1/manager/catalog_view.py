"""Read-only guide to the shipped catalog. Never opens a player record."""
from __future__ import annotations

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk
from unicodedata import normalize

from sc1.campaign import rework_growth
from sc1.campaign.runtime_catalog import load_catalog

KINDS = {"talent": "재능", "curse": "저주"}
RACES = {"terran": "테란", "zerg": "저그", "protoss": "프로토스", "shared": "공통"}
RARITIES = {"common": "일반", "uncommon": "고급", "rare": "희귀", "epic": "영웅", "legendary": "전설"}
CURRENT = "현재"


def _search_key(text: str) -> str:
    value = "".join(normalize("NFKC", text).casefold().split())
    for alias, key in (("아칸", "아콘"), ("다칸", "다크아콘"), ("마나", "에너지"), ("용기병", "드라군"),
                       ("공속", "공격속도"), ("공격간격", "공격속도"), ("공격주기", "공격속도")):
        value = value.replace(alias, key)
    return value


@dataclass(frozen=True)
class Entry:
    identity: str
    kind: str
    name: str
    race: str
    rarity: str
    target: str
    description: str
    status: str
    search_key: str


def catalog_entries() -> list[Entry]:
    catalog = load_catalog(expected_version=2)
    rows = []
    for key in ("talents", "curses"):
        for item in catalog[key]:
            if item.get("rework_revision") != 5:
                status = "구버전"
            elif rework_growth.retired(item):
                status = "삭제됨"
            elif (not item.get("implemented") or rework_growth.unit_offer_removed(item)
                  or item.get("effect", {}).get("offer_retired")):
                status = "선택 제외"
            else:
                status = CURRENT
            kind = "talent" if key == "talents" else "curse"
            race = RACES.get(item.get("race"), "공통")
            rarity = RARITIES[item["rarity"]]
            target = item.get("target") or ""
            description = item.get("description") or ""
            name = item["name"]
            if status == CURRENT and kind == "talent" and item.get("effect_ordinal") == 131:
                description += " 발사 후 목표에 더 빨리 도달하며, 공격 간격은 그대로입니다."
            index = _search_key(" ".join((KINDS[kind], name, race, rarity, target, description)))
            rows.append(Entry(item["id"], KINDS[kind], name, race, rarity, target, description, status, index))
    return sorted(rows, key=lambda row: (row.status != CURRENT, row.name, row.kind))


def matching_entries(rows, query="", kind="", race="", rarity="", include_old=False):
    terms = [_search_key(part) for part in query.split()]
    return [row for row in rows if (include_old or row.status == CURRENT)
            and (not kind or row.kind == kind) and (not race or row.race == race)
            and (not rarity or row.rarity == rarity)
            and all(term in row.search_key for term in terms)]


class CatalogWindow(tk.Toplevel):
    def __init__(self, parent):
        rows = catalog_entries()
        super().__init__(parent)
        self.rows = rows
        self.entries = {row.identity: row for row in rows}
        self.title("전체 재능·저주 도감")
        self.transient(parent)
        self.geometry(f"{min(900, parent.winfo_screenwidth()-48)}x{min(730, parent.winfo_screenheight()-90)}")
        self.minsize(680, 480)
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)
        ttk.Label(frame, text="전체 재능·저주 도감", font=("Malgun Gothic", 16, "bold")).grid(sticky="w")
        ttk.Label(frame, text="획득 여부와 관계없이 살펴볼 수 있습니다. 실제 선택지는 임무와 진행 상황에 따라 달라집니다.",
                  wraplength=630).grid(row=1, column=0, sticky="w", pady=(3, 12))
        filters = ttk.Frame(frame)
        filters.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        self.query = tk.StringVar(self)
        self.include_old = tk.BooleanVar(self, False)
        self.count = tk.StringVar(self)
        ttk.Label(filters, text="검색").pack(side="left")
        search = ttk.Entry(filters, textvariable=self.query, width=16)
        search.pack(side="left", expand=True, fill="x", padx=(6, 8))

        def selector(title, values):
            box = ttk.Combobox(filters, state="readonly", width=10, values=[title, *values])
            box.current(0)
            box.pack(side="left", padx=(0, 6))
            box.bind("<<ComboboxSelected>>", self.refresh)
            return box

        self.kind = selector("전체 종류", KINDS.values())
        self.race = selector("전체 종족", RACES.values())
        self.rarity = selector("전체 등급", RARITIES.values())
        ttk.Button(filters, text="초기화", command=self.reset).pack(side="left")
        listing = ttk.Frame(frame)
        listing.grid(row=3, column=0, sticky="nsew")
        columns = (("kind", "종류", 55), ("name", "이름", 185), ("race", "종족", 85),
                   ("rarity", "등급", 60), ("target", "대상", 225), ("status", "상태", 75))
        self.tree = ttk.Treeview(listing, columns=[col[0] for col in columns], show="headings",
                                 selectmode="browse", height=9)
        for key, label, width in columns:
            self.tree.heading(key, text=label)
            self.tree.column(key, width=width, minwidth=45, stretch=key in ("name", "target"),
                             anchor="w" if key in ("name", "target") else "center")
        scroll = ttk.Scrollbar(listing, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.show_details)
        summary = ttk.Frame(frame)
        summary.grid(row=4, column=0, sticky="ew", pady=8)
        ttk.Label(summary, textvariable=self.count).pack(side="left")
        ttk.Checkbutton(summary, text="구버전·삭제·선택 제외 항목도 보기", variable=self.include_old,
                        command=self.refresh).pack(side="right")
        panel = ttk.Frame(frame)
        panel.grid(row=5, column=0, sticky="ew")
        self.details = tk.Text(panel, height=6, width=1, wrap="char", relief="flat", padx=10, pady=8,
                               font=("Malgun Gothic", 10), state="disabled", takefocus=True)
        self.details.tag_configure("heading", font=("Malgun Gothic", 11, "bold"), spacing3=3)
        bar = ttk.Scrollbar(panel, orient="vertical", command=self.details.yview)
        self.details.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.details.pack(side="left", fill="both", expand=True)
        self.query.trace_add("write", self.refresh)
        self.bind("<Escape>", lambda event: self.destroy())
        self.bind("<Control-f>", lambda event: search.focus_set())
        self.refresh()
        search.focus_set()

    def reset(self):
        for box in (self.kind, self.race, self.rarity):
            box.current(0)
        self.include_old.set(False)
        self.query.set("")

    def refresh(self, *_):
        selected = self.tree.selection()
        filters = [box.get() if box.current() > 0 else "" for box in (self.kind, self.race, self.rarity)]
        matches = matching_entries(self.rows, self.query.get(), *filters, include_old=self.include_old.get())
        self.tree.delete(*self.tree.get_children())
        for row in matches:
            self.tree.insert("", "end", iid=row.identity,
                             values=(row.kind, row.name, row.race, row.rarity, row.target, row.status))
        talents = sum(row.kind == "재능" for row in matches)
        self.count.set(f"재능 {talents}개   ·   저주 {len(matches)-talents}개")
        if matches:
            current = selected[0] if selected and self.tree.exists(selected[0]) else matches[0].identity
            self.tree.selection_set(current)
            self.tree.focus(current)
            self.tree.see(current)
        self.show_details()

    def show_details(self, *_):
        self.details.configure(state="normal")
        self.details.delete("1.0", "end")
        selected = self.tree.selection()
        if not selected:
            self.details.insert("end", "검색 결과가 없습니다. 검색어나 필터를 바꿔 보세요.")
        else:
            row = self.entries[selected[0]]
            self.details.insert("end", f"{row.name}  ·  {row.race} {row.rarity} {row.kind}\n", "heading")
            if row.status != CURRENT:
                self.details.insert("end", f"{row.status} 항목입니다. 현재 선택지에 등장하지 않습니다.\n")
            if row.target:
                self.details.insert("end", f"대상  {row.target}\n")
            self.details.insert("end", row.description)
        self.details.configure(state="disabled")
