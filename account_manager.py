import json
import webbrowser
import sqlite3
import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config_.json"
DB_FILE = str(BASE_DIR / "accounts.db")
CSV_REPORT = BASE_DIR / "accounts_export.csv"

DEFAULT_CONFIG = {
    "app_title": "VANITAS — Universal Account Manager & Listing Generator",
    "game_name": "GAME",
    "regions": ["EU", "ASIA", "NA"],
    "default_drop_label": "Без редкого дропа (Заготовка)",
    "heroes_filter": ["Без редкого дропа (Заготовка)", "5★ Character A", "5★ Character B"],
    "quick_buttons": [
        {"short": "+ Char A", "full": "5★ Character A", "color": "#d9534f"},
        {"short": "+ Char B", "full": "5★ Character B", "color": "#31b0d5"},
        {"short": "+ Weapon", "full": "5★ Sig Weapon", "color": "#d4af37"}
    ],
    "delivery_template": (
        "=== {game_name} ACCOUNT ({region}) ===\n"
        "{hero_line}Edition: {tier_line}\n"
        "------------------------------------\n"
        "Login: {email}\n"
        "Password: {acc_pass}\n"
        "Mail Password: {mail_pass}\n"
        "------------------------------------\n"
        "Resources: {resources}\n"
        "Thank you for your purchase! Please confirm delivery & leave feedback."
    )
}


def load_config():
    if not CONFIG_FILE.exists():
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CONFIG, f, ensure_ascii=False, indent=2)
        return DEFAULT_CONFIG
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


class AccountManagerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.title(self.cfg.get("app_title", "Account Manager"))
        self.geometry("1240x750")
        self.configure(bg="#181a20")

        self.conn = sqlite3.connect(DB_FILE)
        self.visible_ids = []
        self._init_db()
        self._build_ui()
        self.refresh_table()

    def _init_db(self):
        cur = self.conn.cursor()
        default_hero = self.cfg.get("default_drop_label", "Без 5★ (Заготовка)")
        cur.execute(f"""
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL,
                mail_pass TEXT DEFAULT '',
                acc_pass TEXT DEFAULT '',
                region TEXT DEFAULT 'EU',
                is_10of10 INTEGER DEFAULT 0,
                hero TEXT DEFAULT '{default_hero}',
                status TEXT DEFAULT 'READY',
                sold_at TEXT,
                resources TEXT DEFAULT '',
                region_history TEXT,
                note TEXT DEFAULT ''
            )
        """)
        cur.execute("SELECT COUNT(*) FROM accounts")
        if cur.fetchone()[0] == 0:
            q_btns = self.cfg.get("quick_buttons", DEFAULT_CONFIG["quick_buttons"])
            first_hero = q_btns[0]["full"] if q_btns else "5★ Character A"
            demo_rows = [
                ("demo_starter01@example.com", "MailPass123", "GamePass123", "EU", 1, default_hero, "READY", "10 Pulls + Starter Bonus"),
                ("demo_rare02@example.com", "MailPass456", "GamePass456", "NA", 1, first_hero, "READY", "20 Pulls"),
                ("demo_sold03@example.com", "MailPass789", "GamePass789", "ASIA", 0, default_hero, "SOLD", "Starter")
            ]
            cur.executemany(
                "INSERT INTO accounts (email, mail_pass, acc_pass, region, is_10of10, hero, status, resources) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                demo_rows
            )
        self.conn.commit()

    def _build_ui(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", background="#22252e", foreground="#eaecef", fieldbackground="#22252e", rowheight=26, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background="#2b3139", foreground="#f0b90b", font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", "#3b4252")])

        # Верхняя панель
        top_frame = tk.Frame(self, bg="#181a20", pady=8, padx=12)
        top_frame.pack(fill="x")

        self.lbl_stats = tk.Label(top_frame, text="Загрузка...", bg="#181a20", fg="#f0b90b", font=("Segoe UI", 11, "bold"))
        self.lbl_stats.pack(side="left")

        tk.Button(top_frame, text="💬 Фидбек", bg="#2b3139", fg="#2ebd85", font=("Segoe UI", 9, "bold"), relief="flat",
                  padx=10, pady=4, command=self.open_feedback).pack(side="right", padx=(6, 0))
        tk.Button(top_frame, text="🤖 Промпт для ИИ", bg="#3b4252", fg="#f0b90b", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, pady=4, command=self.copy_ai_prompt).pack(side="right", padx=(6, 0))
        tk.Button(top_frame, text="📊 Экспорт CSV", bg="#2b3139", fg="#eaecef", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, pady=4, command=self.export_csv).pack(side="right", padx=(6, 0))
        tk.Button(top_frame, text="📥 Импорт CSV", bg="#2b3139", fg="#eaecef", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, pady=4, command=self.import_csv).pack(side="right", padx=(6, 0))
        tk.Button(top_frame, text="🗑 Удалить", bg="#4a252a", fg="#ff8080", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, pady=4, command=self.delete_selected).pack(side="right", padx=(6, 0))
        tk.Button(top_frame, text="✏️ Изменить", bg="#2b3139", fg="#eaecef", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, pady=4, command=self.open_edit_dialog).pack(side="right", padx=(6, 0))
        tk.Button(top_frame, text="➕ Добавить", bg="#2ebd85", fg="#111317", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, pady=4, command=self.open_add_dialog).pack(side="right")

        # Панель фильтров и быстрой смены статуса
        filter_frame = tk.Frame(self, bg="#20232b", pady=8, padx=12)
        filter_frame.pack(fill="x", padx=10, pady=4)

        tk.Label(filter_frame, text="Статус:", bg="#20232b", fg="#b7bdc6").pack(side="left")
        self.var_status = tk.StringVar(value="ALL")
        cb_st = ttk.Combobox(filter_frame, textvariable=self.var_status, values=["ALL", "READY", "HOLD", "SOLD"], width=8, state="readonly")
        cb_st.pack(side="left", padx=(4, 12))
        cb_st.bind("<<ComboboxSelected>>", lambda e: self.refresh_table())

        tk.Label(filter_frame, text="Тип:", bg="#20232b", fg="#b7bdc6").pack(side="left")
        self.var_type = tk.StringVar(value="ALL")
        cb_tp = ttk.Combobox(filter_frame, textvariable=self.var_type, values=["ALL", "Премиум", "Обычные"], width=12, state="readonly")
        cb_tp.pack(side="left", padx=(4, 12))
        cb_tp.bind("<<ComboboxSelected>>", lambda e: self.refresh_table())

        tk.Label(filter_frame, text="Регион:", bg="#20232b", fg="#b7bdc6").pack(side="left")
        self.var_region = tk.StringVar(value="ALL")
        cb_rg = ttk.Combobox(filter_frame, textvariable=self.var_region, values=["ALL"] + self.cfg.get("regions", ["EU", "ASIA", "NA"]), width=7, state="readonly")
        cb_rg.pack(side="left", padx=(4, 12))
        cb_rg.bind("<<ComboboxSelected>>", lambda e: self.refresh_table())

        tk.Label(filter_frame, text="Дроп:", bg="#20232b", fg="#b7bdc6").pack(side="left")
        self.var_hero = tk.StringVar(value="ALL")
        cb_hr = ttk.Combobox(filter_frame, textvariable=self.var_hero, values=["ALL"] + self.cfg.get("heroes_filter", []), width=22, state="readonly")
        cb_hr.pack(side="left", padx=(4, 12))
        cb_hr.bind("<<ComboboxSelected>>", lambda e: self.refresh_table())

        tk.Button(filter_frame, text="🔍 Обновить", bg="#f0b90b", fg="#181a20", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, command=self.refresh_table).pack(side="left", padx=4)

        # Блок ручной смены статуса выбранной строки
        tk.Label(filter_frame, text="Сменить статус:", bg="#20232b", fg="#b7bdc6").pack(side="right", padx=(8, 4))
        for st_val, st_col in [("SOLD", "#ef4444"), ("HOLD", "#8b5cf6"), ("READY", "#2ebd85")]:
            tk.Button(
                filter_frame, text=st_val, bg=st_col, fg="#111317" if st_val == "READY" else "#ffffff",
                font=("Segoe UI", 8, "bold"), relief="flat", padx=7, pady=2,
                command=lambda s=st_val: self.set_status_selected(s)
            ).pack(side="right", padx=2)

        # Таблица
        table_frame = tk.Frame(self, bg="#181a20", padx=10)
        table_frame.pack(fill="both", expand=True, pady=4)

        cols = ("id", "email", "region", "tier", "hero", "status", "sold_at")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings", selectmode="browse")
        headers = {
            "id": ("ID", 50),
            "email": ("Email / Логин", 250),
            "region": ("Сервер", 75),
            "tier": ("Комплектация", 160),
            "hero": ("Персонаж / Дроп", 250),
            "status": ("Статус", 85),
            "sold_at": ("Дата продажи", 150)
        }
        for c, (title, w) in headers.items():
            self.tree.heading(c, text=title)
            self.tree.column(c, width=w, anchor="center" if c in ("id", "region", "status", "sold_at") else "w")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda e: self.open_reroll_hud())
        scrollbar.pack(side="right", fill="y")

        # Контекстное меню по правому клику
        self.ctx_menu = tk.Menu(self, tearoff=0, bg="#2b3139", fg="#ffffff")
        self.ctx_menu.add_command(label="🚀 Открыть в HUD", command=self.open_reroll_hud)
        self.ctx_menu.add_command(label="✏️ Редактировать запись", command=self.open_edit_dialog)
        self.ctx_menu.add_separator()
        self.ctx_menu.add_command(label="🟢 Статус: READY", command=lambda: self.set_status_selected("READY"))
        self.ctx_menu.add_command(label="🟣 Статус: HOLD (Долгосрок)", command=lambda: self.set_status_selected("HOLD"))
        self.ctx_menu.add_command(label="🔴 Статус: SOLD (Продано)", command=lambda: self.set_status_selected("SOLD"))
        self.ctx_menu.add_separator()
        self.ctx_menu.add_command(label="🗑 Удалить запись", command=self.delete_selected)

        def show_ctx(event):
            row_id = self.tree.identify_row(event.y)
            if row_id:
                self.tree.selection_set(row_id)
                self.ctx_menu.tk_popup(event.x_root, event.y_root)

        self.tree.bind("<Button-3>", show_ctx)

        # Нижняя панель
        action_frame = tk.Frame(self, bg="#20232b", pady=10, padx=12)
        action_frame.pack(fill="x", padx=10, pady=(4, 10))

        reroll_box = tk.LabelFrame(
            action_frame, text=" ⚡ Быстрая разметка и конвейер ", bg="#20232b",
            fg="#f0b90b", font=("Segoe UI", 9, "bold"), padx=8, pady=6
        )
        reroll_box.pack(side="left", fill="y", padx=(0, 10))

        btn_row = tk.Frame(reroll_box, bg="#20232b")
        btn_row.pack(fill="x")

        tk.Button(
            btn_row, text="🚀 Открыть HUD", bg="#3b82f6", fg="#ffffff",
            font=("Segoe UI", 9, "bold"), relief="flat", padx=8, pady=4, command=self.open_reroll_hud
        ).pack(side="left", padx=3)
        tk.Button(
            btn_row, text="📋 Логин", bg="#3b4252", fg="#ffffff",
            font=("Segoe UI", 9), relief="flat", padx=8, pady=4, command=self.copy_login_only
        ).pack(side="left", padx=3)

        default_lbl = self.cfg.get("default_drop_label", "Без 5★ (Заготовка)")
        for btn_cfg in self.cfg.get("quick_buttons", []):
            tk.Button(
                btn_row, text=btn_cfg["short"], bg=btn_cfg["color"],
                fg="#111317" if btn_cfg["color"] == "#d4af37" else "#ffffff",
                font=("Segoe UI", 9, "bold"), relief="flat", padx=6, pady=4,
                command=lambda hf=btn_cfg["full"]: self.assign_hero(hf, append=True)
            ).pack(side="left", padx=2)

        tk.Button(
            btn_row, text="Сброс", bg="#4a505c", fg="#ffffff",
            font=("Segoe UI", 9, "bold"), relief="flat", padx=6, pady=4,
            command=lambda: self.assign_hero(default_lbl, append=False)
        ).pack(side="left", padx=2)

        custom_row = tk.Frame(reroll_box, bg="#20232b")
        custom_row.pack(fill="x", pady=(6, 0))
        tk.Label(custom_row, text="Свой тег / Мотив:", bg="#20232b", fg="#b7bdc6", font=("Segoe UI", 8)).pack(side="left")
        self.var_custom_tag = tk.StringVar()
        ent_custom = tk.Entry(
            custom_row, textvariable=self.var_custom_tag, bg="#2b3139", fg="#ffffff",
            insertbackground="#ffffff", relief="flat", width=34, font=("Segoe UI", 9)
        )
        ent_custom.pack(side="left", padx=6, ipady=2)

        def add_custom_tag():
            val = self.var_custom_tag.get().strip()
            if val:
                self.assign_hero(val, append=True)
                self.var_custom_tag.set("")

        ent_custom.bind("<Return>", lambda e: add_custom_tag())
        tk.Button(
            custom_row, text="➕ Добавить в связку", bg="#3b4252", fg="#f0b90b",
            font=("Segoe UI", 8, "bold"), relief="flat", padx=8, pady=2, command=add_custom_tag
        ).pack(side="left")

        sell_box = tk.LabelFrame(
            action_frame, text=" 💰 Выдача покупателю (1 клик) ", bg="#20232b",
            fg="#2ebd85", font=("Segoe UI", 9, "bold"), padx=8, pady=6
        )
        sell_box.pack(side="right", fill="y")

        tk.Button(
            sell_box, text="✅ ПРОДАТЬ + СКОПИРОВАТЬ ДАННЫЕ", bg="#2ebd85", fg="#111317",
            font=("Segoe UI", 10, "bold"), relief="flat", padx=12, pady=8, command=self.sell_selected
        ).pack(side="left", padx=4)

    def refresh_table(self):
        prev_selected = self._get_selected_id()
        for item in self.tree.get_children():
            self.tree.delete(item)

        cur = self.conn.cursor()
        query = "SELECT id, email, region, is_10of10, hero, status, sold_at FROM accounts WHERE 1=1"
        params = []

        if self.var_status.get() != "ALL":
            query += " AND status = ?"
            params.append(self.var_status.get())
        if self.var_type.get() == "Премиум":
            query += " AND is_10of10 = 1"
        elif self.var_type.get() == "Обычные":
            query += " AND is_10of10 = 0"
        if self.var_region.get() != "ALL":
            query += " AND region = ?"
            params.append(self.var_region.get())
        if self.var_hero.get() != "ALL":
            query += " AND hero LIKE ?"
            params.append(f"%{self.var_hero.get()}%")

        query += " ORDER BY is_10of10 DESC, id ASC"
        cur.execute(query, params)
        rows = cur.fetchall()

        self.visible_ids = [r[0] for r in rows]
        default_lbl = self.cfg.get("default_drop_label", "Без 5★ (Заготовка)")
        for r in rows:
            tier_txt = "Премиум (Бонус)" if r[3] == 1 else "Стандарт"
            hero_txt = r[4] or default_lbl
            sold_txt = r[6] or "—"
            iid = self.tree.insert("", "end", values=(r[0], r[1], r[2], tier_txt, hero_txt, r[5], sold_txt))
            if str(r[0]) == str(prev_selected):
                self.tree.selection_set(iid)

        cur.execute("SELECT COUNT(*) FROM accounts WHERE status='READY'")
        ready_cnt = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM accounts WHERE status='READY' AND is_10of10=1")
        ready10_cnt = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM accounts WHERE status='HOLD'")
        hold_cnt = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM accounts WHERE status='SOLD'")
        sold_cnt = cur.fetchone()[0]
        self.lbl_stats.config(
            text=f"READY: {ready_cnt} (Прем: {ready10_cnt})  |  HOLD: {hold_cnt}  |  SOLD: {sold_cnt}  |  Показано: {len(rows)}"
        )

    def _get_selected_id(self):
        sel = self.tree.selection()
        if not sel:
            children = self.tree.get_children()
            if not children:
                return None
            self.tree.selection_set(children[0])
            sel = (children[0],)
        return int(self.tree.item(sel[0], "values")[0])

    def set_status_selected(self, new_status):
        acc_id = self._get_selected_id()
        if not acc_id:
            return
        sold_time = datetime.now().strftime("%Y-%m-%d %H:%M") if new_status == "SOLD" else None
        self.conn.execute("UPDATE accounts SET status = ?, sold_at = ? WHERE id = ?", (new_status, sold_time, acc_id))
        self.conn.commit()
        self.refresh_table()

    def delete_selected(self):
        acc_id = self._get_selected_id()
        if not acc_id:
            return
        if messagebox.askyesno("Подтверждение", f"Удалить аккаунт ID #{acc_id} из базы?"):
            self.conn.execute("DELETE FROM accounts WHERE id = ?", (acc_id,))
            self.conn.commit()
            self.refresh_table()

    def open_add_dialog(self):
        self._open_record_dialog(mode="add")

    def open_edit_dialog(self):
        acc_id = self._get_selected_id()
        if acc_id:
            self._open_record_dialog(mode="edit", acc_id=acc_id)

    def _open_record_dialog(self, mode="add", acc_id=None):
        dlg = tk.Toplevel(self)
        dlg.title("Добавить аккаунт" if mode == "add" else f"Редактировать ID #{acc_id}")
        dlg.geometry("400x370")
        dlg.configure(bg="#1c1f26")
        dlg.attributes("-topmost", True)

        existing = None
        if mode == "edit" and acc_id:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT email, acc_pass, mail_pass, region, is_10of10, hero, status, COALESCE(resources, '') FROM accounts WHERE id = ?",
                (acc_id,)
            )
            existing = cur.fetchone()

        fields = {}
        init_map = {
            "email": existing[0] if existing else "",
            "acc_pass": existing[1] if existing else "",
            "mail_pass": existing[2] if existing else "",
            "hero": existing[5] if existing else self.cfg.get("default_drop_label", "Без 5★ (Заготовка)"),
            "resources": existing[7] if existing else ""
        }
        for lbl_txt, key in [
            ("Email / Логин:", "email"),
            ("Пароль от игры:", "acc_pass"),
            ("Пароль от почты:", "mail_pass"),
            ("Персонаж / Дроп:", "hero"),
            ("Ресурсы / Заметка:", "resources")
        ]:
            row = tk.Frame(dlg, bg="#1c1f26", pady=4, padx=12)
            row.pack(fill="x")
            tk.Label(row, text=lbl_txt, bg="#1c1f26", fg="#eaecef", width=16, anchor="w").pack(side="left")
            ent = tk.Entry(row, bg="#2b3139", fg="#ffffff", insertbackground="#ffffff", relief="flat")
            ent.insert(0, init_map[key])
            ent.pack(side="right", fill="x", expand=True)
            fields[key] = ent

        reg_row = tk.Frame(dlg, bg="#1c1f26", pady=4, padx=12)
        reg_row.pack(fill="x")
        tk.Label(reg_row, text="Регион:", bg="#1c1f26", fg="#eaecef", width=16, anchor="w").pack(side="left")
        regions_list = self.cfg.get("regions", ["EU", "ASIA", "NA"])
        reg_var = tk.StringVar(value=existing[3] if existing else regions_list[0])
        ttk.Combobox(reg_row, textvariable=reg_var, values=regions_list, state="readonly").pack(side="right", fill="x", expand=True)

        st_row = tk.Frame(dlg, bg="#1c1f26", pady=4, padx=12)
        st_row.pack(fill="x")
        tk.Label(st_row, text="Статус:", bg="#1c1f26", fg="#eaecef", width=16, anchor="w").pack(side="left")
        st_var = tk.StringVar(value=existing[6] if existing else "READY")
        ttk.Combobox(st_row, textvariable=st_var, values=["READY", "HOLD", "SOLD"], state="readonly").pack(side="right", fill="x", expand=True)

        prem_var = tk.IntVar(value=existing[4] if existing else 1)
        tk.Checkbutton(
            dlg, text="Премиум комплектация (бонус)", variable=prem_var,
            bg="#1c1f26", fg="#f0b90b", selectcolor="#2b3139"
        ).pack(pady=6)

        def save_record():
            em = fields["email"].get().strip()
            if not em:
                return
            st_now = st_var.get()
            sold_t = datetime.now().strftime("%Y-%m-%d %H:%M") if st_now == "SOLD" else None
            if mode == "add":
                self.conn.execute(
                    "INSERT INTO accounts (email, acc_pass, mail_pass, region, is_10of10, hero, status, sold_at, resources) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        em,
                        fields["acc_pass"].get().strip(),
                        fields["mail_pass"].get().strip(),
                        reg_var.get(),
                        prem_var.get(),
                        fields["hero"].get().strip(),
                        st_now,
                        sold_t,
                        fields["resources"].get().strip()
                    )
                )
            else:
                self.conn.execute(
                    "UPDATE accounts SET email=?, acc_pass=?, mail_pass=?, region=?, is_10of10=?, hero=?, status=?, sold_at=?, resources=? WHERE id=?",
                    (
                        em,
                        fields["acc_pass"].get().strip(),
                        fields["mail_pass"].get().strip(),
                        reg_var.get(),
                        prem_var.get(),
                        fields["hero"].get().strip(),
                        st_now,
                        sold_t,
                        fields["resources"].get().strip(),
                        acc_id
                    )
                )
            self.conn.commit()
            self.refresh_table()
            dlg.destroy()

        tk.Button(
            dlg, text="✅ Сохранить", bg="#2ebd85", fg="#111317",
            font=("Segoe UI", 9, "bold"), relief="flat", padx=14, pady=6, command=save_record
        ).pack(pady=8)

    def copy_login_only(self):
        acc_id = self._get_selected_id()
        if not acc_id:
            return
        cur = self.conn.cursor()
        cur.execute("SELECT email, acc_pass FROM accounts WHERE id = ?", (acc_id,))
        email_val, acc_pass = cur.fetchone()
        self.clipboard_clear()
        self.clipboard_append(email_val)
        self.update()
        messagebox.showinfo("Скопировано", f"Логин скопирован в буфер:\n{email_val}\n\nПароль: {acc_pass}")

    def assign_hero(self, hero_name, append=True):
        acc_id = self._get_selected_id()
        if not acc_id:
            return
        default_lbl = self.cfg.get("default_drop_label", "Без 5★ (Заготовка)")
        cur = self.conn.cursor()
        if not append or hero_name == default_lbl:
            new_val = default_lbl
        else:
            cur.execute("SELECT hero FROM accounts WHERE id = ?", (acc_id,))
            cur_val = cur.fetchone()[0] or ""
            if not cur_val or cur_val == default_lbl:
                new_val = hero_name
            else:
                new_val = f"{cur_val} + {hero_name}"
        cur.execute("UPDATE accounts SET hero = ? WHERE id = ?", (new_val, acc_id))
        self.conn.commit()
        self.refresh_table()

    def sell_selected(self):
        acc_id = self._get_selected_id()
        if not acc_id:
            return
        cur = self.conn.cursor()
        cur.execute(
            "SELECT email, mail_pass, acc_pass, region, is_10of10, hero, COALESCE(resources, '') FROM accounts WHERE id = ?",
            (acc_id,)
        )
        row = cur.fetchone()
        if not row:
            return
        email_val, m_pass, a_pass, reg, is10, hero, res = row
        default_lbl = self.cfg.get("default_drop_label", "Без 5★ (Заготовка)")
        tier_line = "Premium Starter Edition" if is10 == 1 else "Standard Starter Account"
        hero_line = f"Character / Drop: {hero}\n" if hero and hero != default_lbl else ""

        tpl = self.cfg.get("delivery_template", DEFAULT_CONFIG["delivery_template"])
        delivery_text = tpl.format(
            game_name=self.cfg.get("game_name", "GAME"),
            region=reg,
            hero_line=hero_line,
            tier_line=tier_line,
            email=email_val,
            acc_pass=a_pass,
            mail_pass=m_pass,
            resources=res or "Standard"
        )

        self.clipboard_clear()
        self.clipboard_append(delivery_text)
        self.update()

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        cur.execute("UPDATE accounts SET status = 'SOLD', sold_at = ? WHERE id = ?", (now_str, acc_id))
        self.conn.commit()
        self.refresh_table()
        messagebox.showinfo("Выдано!",
                            f"Аккаунт {email_val} помечен как SOLD.\nШаблон выдачи скопирован в буфер (Ctrl+V).")

    def export_csv(self):
        cur = self.conn.cursor()
        cur.execute(
            "SELECT id, email, mail_pass, acc_pass, region, is_10of10, hero, status, sold_at, resources FROM accounts ORDER BY is_10of10 DESC, id ASC"
        )
        with open(CSV_REPORT, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(
                ["ID", "Email", "Mail Password", "Game Password", "Server", "Premium", "Drop", "Status", "Sold At",
                 "Resources"])
            writer.writerows(cur.fetchall())
        messagebox.showinfo("Экспорт завершён", f"CSV сохранён:\n{CSV_REPORT}")

    def import_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        added = 0
        default_reg = self.cfg.get("regions", ["EU"])[0]
        default_lbl = self.cfg.get("default_drop_label", "Без 5★ (Заготовка)")
        with open(path, "r", encoding="utf-8-sig") as f:
            sample = f.read(1024)
            f.seek(0)
            delim = ";" if sample.count(";") >= sample.count(",") else ","
            reader = csv.reader(f, delimiter=delim)
            for row in reader:
                if len(row) >= 2 and "@" in row[0]:
                    em = row[0].strip()
                    ap = row[1].strip()
                    mp = row[2].strip() if len(row) > 2 else ""
                    rg = row[3].strip() if len(row) > 3 and row[3].strip() else default_reg
                    self.conn.execute(
                        "INSERT INTO accounts (email, acc_pass, mail_pass, region, hero) VALUES (?, ?, ?, ?, ?)",
                        (em, ap, mp, rg, default_lbl)
                    )
                    added += 1
        self.conn.commit()
        self.refresh_table()
        messagebox.showinfo("Импорт завершён", f"Загружено аккаунтов: {added}")

    def open_reroll_hud(self):
        acc_id = self._get_selected_id()
        if not acc_id:
            return
        hud = tk.Toplevel(self)
        hud.title("VANITAS — Быстрый конвейер (HUD)")
        hud.geometry("460x540")
        hud.minsize(460, 540)
        hud.configure(bg="#14161b")
        hud.attributes("-topmost", True)

        def load_acc(target_id):
            cur = self.conn.cursor()
            cur.execute(
                "SELECT id, email, acc_pass, region, is_10of10, hero, status, COALESCE(resources, ''), COALESCE(region_history, region) FROM accounts WHERE id = ?",
                (target_id,)
            )
            row = cur.fetchone()
            if not row:
                return
            aid, em, apass, reg, is10, hero, st, res_txt, reg_hist = row
            self.current_hud_id = aid
            lbl_hist.config(text=f"История серверов: {reg_hist}")
            ent_res.delete(0, "end")
            ent_res.insert(0, res_txt)
            tier_txt = "★ ПРЕМИУМ ★" if is10 == 1 else "Стандарт"
            lbl_top.config(text=f"ID #{aid} [{st}]  |  {reg}  |  {tier_txt}", fg="#f0b90b" if is10 == 1 else "#2ebd85")
            lbl_em.config(text=em)
            lbl_pw.config(text=apass)
            lbl_hero.config(text=f"Текущий дроп: {hero}")

        def copy_str(val, btn, orig_txt):
            self.clipboard_clear()
            self.clipboard_append(val)
            self.update()
            btn.config(text="✅ Скопировано!")
            hud.after(900, lambda: btn.config(text=orig_txt))

        def mark_hud(h_name, append=True):
            default_lbl = self.cfg.get("default_drop_label", "Без 5★ (Заготовка)")
            cur = self.conn.cursor()
            if not append or not h_name:
                new_v = default_lbl
            else:
                cur.execute("SELECT hero FROM accounts WHERE id = ?", (self.current_hud_id,))
                cv = cur.fetchone()[0] or ""
                new_v = h_name if (not cv or cv == default_lbl) else f"{cv} + {h_name}"
            cur.execute("UPDATE accounts SET hero = ? WHERE id = ?", (new_v, self.current_hud_id))
            self.conn.commit()
            self.refresh_table()
            load_acc(self.current_hud_id)

        def next_acc():
            if not self.visible_ids or self.current_hud_id not in self.visible_ids:
                return
            idx = self.visible_ids.index(self.current_hud_id)
            if idx + 1 < len(self.visible_ids):
                load_acc(self.visible_ids[idx + 1])
            else:
                messagebox.showinfo("Конец списка", "Это последняя запись в текущем списке!", parent=hud)

        def prev_acc():
            if not self.visible_ids or self.current_hud_id not in self.visible_ids:
                return
            idx = self.visible_ids.index(self.current_hud_id)
            if idx - 1 >= 0:
                load_acc(self.visible_ids[idx - 1])
            else:
                messagebox.showinfo("Начало списка", "Это первая запись в текущем списке!", parent=hud)

        lbl_top = tk.Label(hud, text="", bg="#1c1f26", font=("Segoe UI", 10, "bold"), pady=8)
        lbl_top.pack(fill="x")

        box_em = tk.Frame(hud, bg="#14161b", pady=6, padx=12)
        box_em.pack(fill="x")
        lbl_em = tk.Label(box_em, text="", bg="#14161b", fg="#ffffff", font=("Consolas", 10, "bold"))
        lbl_em.pack(side="left")
        btn_em = tk.Button(
            box_em, text="📋 Логин", bg="#2b3139", fg="#f0b90b", font=("Segoe UI", 9, "bold"),
            relief="flat", padx=10, command=lambda: copy_str(lbl_em.cget("text"), btn_em, "📋 Логин")
        )
        btn_em.pack(side="right")

        box_pw = tk.Frame(hud, bg="#14161b", pady=4, padx=12)
        box_pw.pack(fill="x")
        lbl_pw = tk.Label(box_pw, text="", bg="#14161b", fg="#eaecef", font=("Consolas", 10))
        lbl_pw.pack(side="left")
        btn_pw = tk.Button(
            box_pw, text="📋 Пароль", bg="#2b3139", fg="#2ebd85", font=("Segoe UI", 9, "bold"),
            relief="flat", padx=10, command=lambda: copy_str(lbl_pw.cget("text"), btn_pw, "📋 Пароль")
        )
        btn_pw.pack(side="right")

        lbl_hero = tk.Label(hud, text="", bg="#14161b", fg="#f0b90b", font=("Segoe UI", 9, "bold"), pady=6)
        lbl_hero.pack()

        grid_h = tk.Frame(hud, bg="#14161b", padx=10)
        grid_h.pack(fill="x")
        for idx, b_cfg in enumerate(self.cfg.get("quick_buttons", [])[:6]):
            tk.Button(
                grid_h, text=b_cfg["short"], bg=b_cfg["color"],
                fg="#111317" if b_cfg["color"] == "#d4af37" else "#ffffff",
                font=("Segoe UI", 8, "bold"), relief="flat", width=12, pady=4,
                command=lambda f_name=b_cfg["full"]: mark_hud(f_name, True)
            ).grid(row=idx // 3, column=idx % 3, padx=3, pady=3)

        def switch_region_hud(new_reg):
            cur = self.conn.cursor()
            cur.execute("SELECT region, COALESCE(region_history, region) FROM accounts WHERE id = ?", (self.current_hud_id,))
            cur_r, hist_r = cur.fetchone()
            if cur_r == new_reg:
                return
            updated_hist = f"{hist_r} (провал) -> {new_reg}"
            default_lbl = self.cfg.get("default_drop_label", "Без 5★ (Заготовка)")
            cur.execute(
                "UPDATE accounts SET region = ?, region_history = ?, hero = ? WHERE id = ?",
                (new_reg, updated_hist, default_lbl, self.current_hud_id)
            )
            self.conn.commit()
            self.refresh_table()
            load_acc(self.current_hud_id)

        reg_panel = tk.Frame(hud, bg="#1c1f26", pady=6, padx=12)
        reg_panel.pack(fill="x", pady=(4, 4))
        tk.Label(reg_panel, text="Смена региона:", bg="#1c1f26", fg="#848e9c", font=("Segoe UI", 8, "bold")).pack(side="left")
        for r_btn in self.cfg.get("regions", ["EU", "ASIA", "NA"]):
            tk.Button(
                reg_panel, text=f"➡ {r_btn}", bg="#2b3139", fg="#f0b90b", font=("Segoe UI", 8, "bold"),
                relief="flat", padx=8, pady=2, command=lambda nr=r_btn: switch_region_hud(nr)
            ).pack(side="right", padx=2)

        lbl_hist = tk.Label(hud, text="", bg="#14161b", fg="#2ebd85", font=("Segoe UI", 8, "bold"))
        lbl_hist.pack(anchor="w", padx=12, pady=(0, 4))

        res_box = tk.Frame(hud, bg="#14161b", pady=4, padx=12)
        res_box.pack(fill="x")
        tk.Label(res_box, text="Остаток ресурсов:", bg="#14161b", fg="#848e9c", font=("Segoe UI", 8)).pack(side="left")
        ent_res = tk.Entry(res_box, bg="#2b3139", fg="#eaecef", insertbackground="#ffffff", relief="flat", width=32, font=("Segoe UI", 8))
        ent_res.pack(side="right")

        def save_res(event=None):
            self.conn.execute("UPDATE accounts SET resources = ? WHERE id = ?", (ent_res.get().strip(), self.current_hud_id))
            self.conn.commit()
            self.refresh_table()

        ent_res.bind("<FocusOut>", save_res)
        ent_res.bind("<Return>", save_res)

        def toggle_hold_hud():
            save_res()
            cur = self.conn.cursor()
            cur.execute("SELECT status FROM accounts WHERE id = ?", (self.current_hud_id,))
            cur_st = cur.fetchone()[0]
            nxt_st = "READY" if cur_st in ("HOLD", "SOLD") else "HOLD"
            self.conn.execute("UPDATE accounts SET status = ?, sold_at = NULL WHERE id = ?", (nxt_st, self.current_hud_id))
            self.conn.commit()
            self.refresh_table()
            load_acc(self.current_hud_id)

        tmr_state = {"sec": 0, "running": False, "last_lap": 0}
        laps_data = [("01. Старт сессии", 40), ("02. Основной этап", 120), ("03. Проверка и финал", 90)]

        def tick_timer():
            if tmr_state["running"]:
                tmr_state["sec"] += 1
                m, s = divmod(tmr_state["sec"], 60)
                lbl_tmr.config(text=f"⏱ {m:02d}:{s:02d}")
                hud.after(1000, tick_timer)

        def toggle_timer():
            tmr_state["running"] = not tmr_state["running"]
            btn_tmr.config(text="⏸ Пауза" if tmr_state["running"] else "▶ Старт")
            if tmr_state["running"]:
                hud.after(1000, tick_timer)

        def reset_timer():
            tmr_state["running"] = False
            tmr_state["sec"] = 0
            tmr_state["last_lap"] = 0
            btn_tmr.config(text="▶ Старт")
            lbl_tmr.config(text="⏱ 00:00")

        def open_timer_window():
            tw = tk.Toplevel(hud)
            tw.title("Трекер этапов (сек.)")
            tw.geometry("540x400")
            tw.configure(bg="#14161b")
            tw.attributes("-topmost", True)

            top_t = tk.Frame(tw, bg="#1c1f26", pady=8, padx=10)
            top_t.pack(fill="x")
            tk.Label(top_t, text="Этап:", bg="#1c1f26", fg="#eaecef", font=("Segoe UI", 8)).pack(side="left")
            e_name = tk.Entry(top_t, bg="#2b3139", fg="#ffffff", insertbackground="#ffffff", relief="flat", width=22)
            e_name.pack(side="left", padx=4)
            tk.Label(top_t, text="Сек (+/-):", bg="#1c1f26", fg="#eaecef", font=("Segoe UI", 8)).pack(side="left")
            e_sec = tk.Entry(top_t, bg="#2b3139", fg="#f0b90b", insertbackground="#ffffff", relief="flat", width=7)
            e_sec.pack(side="left", padx=4)

            txt_log = tk.Text(tw, bg="#1c1f26", fg="#eaecef", font=("Consolas", 9), relief="flat", padx=8, pady=8)
            txt_log.pack(fill="both", expand=True, padx=10, pady=8)

            def render_laps():
                txt_log.delete("1.0", "end")
                tot = 0
                for i, (nm, sc) in enumerate(laps_data, 1):
                    tot += sc
                    mm, ss = divmod(max(0, sc), 60)
                    tm, ts = divmod(max(0, tot), 60)
                    sign = "+" if sc >= 0 else "-"
                    txt_log.insert("end", f"{i:02d}. {nm:<24} | {sign}{abs(sc):>4} сек ({mm:02d}:{ss:02d}) | Итого: {tm:02d}:{ts:02d}\n")

            def add_lap(use_live=False):
                nm = e_name.get().strip() or f"Этап #{len(laps_data)+1}"
                if use_live:
                    sc = tmr_state["sec"] - tmr_state["last_lap"]
                    tmr_state["last_lap"] = tmr_state["sec"]
                else:
                    try:
                        sc = int(e_sec.get().strip())
                    except ValueError:
                        return
                laps_data.append((nm, sc))
                e_name.delete(0, "end")
                e_sec.delete(0, "end")
                render_laps()

            tk.Button(
                top_t, text="+ Вписать сек", bg="#2ebd85", fg="#14161b", font=("Segoe UI", 8, "bold"),
                relief="flat", padx=8, command=lambda: add_lap(False)
            ).pack(side="left", padx=3)
            tk.Button(
                top_t, text="⏱ Отсечка", bg="#f0b90b", fg="#14161b", font=("Segoe UI", 8, "bold"),
                relief="flat", padx=8, command=lambda: add_lap(True)
            ).pack(side="left", padx=3)

            bot_t = tk.Frame(tw, bg="#14161b", pady=6, padx=10)
            bot_t.pack(fill="x")
            tk.Button(
                bot_t, text="🗑 Очистить", bg="#4a505c", fg="#ffffff", font=("Segoe UI", 8),
                relief="flat", padx=8, command=lambda: (laps_data.clear(), render_laps())
            ).pack(side="left")
            tk.Button(
                bot_t, text="📋 Скопировать отчёт", bg="#3b82f6", fg="#ffffff", font=("Segoe UI", 8, "bold"),
                relief="flat", padx=10, command=lambda: (self.clipboard_clear(), self.clipboard_append(txt_log.get("1.0", "end")))
            ).pack(side="right")
            render_laps()

        tmr_box = tk.Frame(hud, bg="#1c1f26", pady=5, padx=12)
        tmr_box.pack(fill="x", pady=(4, 0))
        lbl_tmr = tk.Label(tmr_box, text="⏱ 00:00", bg="#1c1f26", fg="#f0b90b", font=("Consolas", 11, "bold"))
        lbl_tmr.pack(side="left")
        tk.Button(
            tmr_box, text="📊 Этапы / Сек", bg="#3b4252", fg="#ffffff", font=("Segoe UI", 8, "bold"),
            relief="flat", padx=8, pady=2, command=open_timer_window
        ).pack(side="right", padx=(4, 0))
        tk.Button(
            tmr_box, text="🔄", bg="#4a505c", fg="#ffffff", font=("Segoe UI", 8, "bold"),
            relief="flat", padx=6, pady=2, command=reset_timer
        ).pack(side="right", padx=2)
        btn_tmr = tk.Button(
            tmr_box, text="▶ Старт", bg="#2ebd85", fg="#14161b", font=("Segoe UI", 8, "bold"),
            relief="flat", padx=8, pady=2, command=toggle_timer
        )
        btn_tmr.pack(side="right", padx=2)

        mkt_box = tk.Frame(hud, bg="#1c1f26", pady=5, padx=12)
        mkt_box.pack(fill="x", pady=(4, 0))
        tk.Label(mkt_box, text="Биржи:", bg="#1c1f26", fg="#848e9c", font=("Segoe UI", 8, "bold")).pack(side="left")
        for m_name, m_url, m_col in [
            ("FunPay", "https://funpay.com", "#3b82f6"),
            ("Playerok", "https://playerok.com", "#8b5cf6"),

            ("G2G", "https://g2g.com", "#ef4444"),
            ("ZeusX", "https://zeusx.com", "#f59e0b")
        ]:
            tk.Button(
                mkt_box, text=m_name, bg=m_col, fg="#ffffff", font=("Segoe UI", 8, "bold"),
                relief="flat", padx=8, pady=2, command=lambda u=m_url: webbrowser.open(u)
            ).pack(side="right", padx=2)

        bot_h = tk.Frame(hud, bg="#14161b", pady=8, padx=12)
        bot_h.pack(fill="x", side="bottom")
        tk.Button(
            bot_h, text="🔄 Сброс", bg="#4a505c", fg="#ffffff", font=("Segoe UI", 9),
            relief="flat", padx=8, pady=4, command=lambda: mark_hud("", False)
        ).pack(side="left")
        tk.Button(
            bot_h, text="🔁 HOLD / READY", bg="#6f42c1", fg="#ffffff", font=("Segoe UI", 8, "bold"),
            relief="flat", padx=8, pady=4, command=toggle_hold_hud
        ).pack(side="left", padx=(5, 0))
        tk.Button(
            bot_h, text="➡ Следующий", bg="#2ebd85", fg="#14161b", font=("Segoe UI", 9, "bold"),
            relief="flat", padx=12, pady=4, command=next_acc
        ).pack(side="right")
        tk.Button(
            bot_h, text="⬅ Предыдущий", bg="#3b4252", fg="#ffffff", font=("Segoe UI", 9, "bold"),
            relief="flat", padx=12, pady=4, command=prev_acc
        ).pack(side="right", padx=(0, 6))

        load_acc(acc_id)

    def open_feedback(self):
        fb_url = self.cfg.get("feedback_url", "https://github.com")
        ver = self.cfg.get("version", "1.0.0")
        info_txt = f"VANITAS Manager v{ver} — обратная связь / предложение функции"
        self.clipboard_clear()
        self.clipboard_append(info_txt)
        self.update()
        webbrowser.open(fb_url)
        messagebox.showinfo("Обратная связь", "Открыта страница поддержки.\nЗаголовок с версией программы скопирован в буфер обмена!")

    def copy_ai_prompt(self):
        acc_id = self._get_selected_id()
        if not acc_id:
            return
        cur = self.conn.cursor()
        cur.execute("SELECT region, is_10of10, hero, COALESCE(resources, ''), status FROM accounts WHERE id = ?", (acc_id,))
        reg, is10, hero, res_txt, st = cur.fetchone()
        tpl = self.cfg.get("ai_prompt_template", DEFAULT_CONFIG["ai_prompt_template"])
        prompt_txt = tpl.format(
            project_name=self.cfg.get("project_name", "PROJECT"),
            region=reg,
            priority="ДА" if is10 == 1 else "НЕТ",
            hero=hero,
            resources=res_txt or "Стандарт"
        )
        self.clipboard_clear()
        self.clipboard_append(prompt_txt)
        self.update()
        messagebox.showinfo("Готово!", "Промпт-сводка скопирована в буфер обмена!")

if __name__ == "__main__":
    app = AccountManagerApp()
    app.mainloop()
