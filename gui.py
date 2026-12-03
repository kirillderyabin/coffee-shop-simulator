"""Десктопная версия Coffee Shop Simulator."""

from copy import deepcopy
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from main import CoffeeShop, INGREDIENTS, RECIPES, SAVE_PATH, backup_path, load_game, save_game


BACKGROUND = "#F5EFE6"
CARD = "#FFFCF6"
INK = "#3D2B23"
MUTED = "#705B4B"
ACCENT = "#734932"
SUCCESS = "#346044"
ERROR = "#9B302D"


def money(amount):
    return f"{amount:,} ₽".replace(",", " ")


def label(parent, text="", *, variable=None, size=11, bold=False, color=INK):
    return tk.Label(parent, text=text, textvariable=variable, bg=parent["bg"], fg=color,
                    font=("Segoe UI", size, "bold" if bold else "normal"), justify="left")


def button(parent, text, command, *, primary=False):
    return tk.Button(parent, text=text, command=command, bg=ACCENT if primary else BACKGROUND,
                     fg="white" if primary else INK, disabledforeground=MUTED,
                     activebackground="#E3D3C4", activeforeground=INK,
                     font=("Segoe UI", 10), relief="flat", padx=12, pady=5, cursor="hand2")


class CoffeeShopApp:
    def __init__(self, root: tk.Tk, shop: CoffeeShop | None = None, *, save_path=SAVE_PATH):
        self.root = root
        self.shop = CoffeeShop() if shop is None else shop
        self.saved_shop = deepcopy(self.shop)
        self.save_path = Path(save_path)
        root.title("Coffee Shop Simulator — Моя кофейня")
        root.configure(bg=BACKGROUND)
        root.protocol("WM_DELETE_WINDOW", self.close)

        file_menu = tk.Menu(root, tearoff=False)
        menu = tk.Menu(root)
        menu.add_cascade(label="Игра", menu=file_menu)
        file_menu.add_command(label="Сохранить игру", command=self.save)
        file_menu.add_command(label="Загрузить игру", command=self.load)
        file_menu.add_command(label="Восстановить резервную копию", command=lambda: self.load(backup=True))
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.close)
        root.configure(menu=menu)

        header = tk.Frame(root, bg=ACCENT, padx=22, pady=12)
        header.pack(fill="x")
        label(header, "Моя кофейня", size=22, bold=True, color=CARD).pack(side="left")
        self.budget_text = tk.StringVar(root)
        label(header, variable=self.budget_text, size=18, bold=True, color=CARD).pack(side="right")
        label(header, "Бюджет  ", color="#F4DECB").pack(side="right")

        self.message_text = tk.StringVar(root, "Пригласите первого посетителя за стойку.")
        self.message_label = tk.Label(root, textvariable=self.message_text, bg=BACKGROUND, fg=MUTED,
                                      anchor="w", justify="left", font=("Segoe UI", 10))
        self.message_label.pack(side="bottom", fill="x", padx=18, pady=8)
        self.message_label.bind("<Configure>", lambda event: self.message_label.configure(wraplength=event.width))

        self.tabs = ttk.Notebook(root)
        self.tabs.pack(expand=True, fill="both", padx=14, pady=(14, 0))
        counter = self.page("Стойка")
        kitchen = self.page("Рецепты")
        report = self.page("Отчёт")
        self.order_text = tk.StringVar(root)
        label(counter, "Заказ посетителя", size=16, bold=True).pack(anchor="w")
        label(counter, variable=self.order_text, size=12).pack(anchor="w", pady=6)
        actions = tk.Frame(counter, bg=CARD)
        actions.pack(fill="x")
        self.invite_button = button(actions, "Пригласить посетителя", self.invite, primary=True)
        self.serve_button = button(actions, "Обслужить", self.serve, primary=True)
        self.decline_button = button(actions, "Отклонить", self.decline)
        for action in (self.invite_button, self.serve_button, self.decline_button):
            action.pack(side="left", padx=(0, 6))

        ttk.Separator(counter).pack(fill="x", pady=14)
        label(counter, "Склад", size=16, bold=True).pack(anchor="w")
        self.stock_text = {}
        self.buy_buttons = {}
        for key, item in INGREDIENTS.items():
            row = tk.Frame(counter, bg=CARD)
            row.pack(fill="x", pady=4)
            self.stock_text[key] = tk.StringVar(root)
            label(row, item.name, bold=True).pack(side="left")
            label(row, variable=self.stock_text[key], color=MUTED).pack(side="left", padx=10)
            purchase = button(row, f"{item.package.capitalize()} · {money(item.price)}",
                              lambda ingredient=key: self.buy(ingredient))
            purchase.pack(side="right")
            self.buy_buttons[key] = purchase

        label(kitchen, "Учебное приготовление", size=16, bold=True).pack(anchor="w")
        label(kitchen, "Расходует ингредиенты. Для продажи обслужите гостя за стойкой.",
              color=MUTED).pack(anchor="w", pady=(2, 10))
        self.recipe_keys = list(RECIPES)
        self.recipe = ttk.Combobox(kitchen, state="readonly", values=[r.name for r in RECIPES.values()])
        self.recipe.current(0)
        self.recipe.pack(anchor="w")
        self.recipe.bind("<<ComboboxSelected>>", lambda event: self.refresh_recipe())
        self.recipe_text = tk.StringVar(root)
        label(kitchen, variable=self.recipe_text).pack(anchor="w", pady=8)
        quantity_row = tk.Frame(kitchen, bg=CARD)
        quantity_row.pack(anchor="w", pady=4)
        label(quantity_row, "Чашек").pack(side="left")
        self.quantity = tk.StringVar(root, "1")
        ttk.Entry(quantity_row, textvariable=self.quantity, width=8).pack(side="left", padx=8)
        kitchen_actions = tk.Frame(kitchen, bg=CARD)
        kitchen_actions.pack(anchor="w", pady=8)
        self.prepare_button = button(kitchen_actions, "Приготовить", self.prepare, primary=True)
        self.prepare_button.pack(side="left", padx=(0, 8))
        self.supply_button = button(kitchen_actions, "Закупить по рецепту…", self.purchase_plan)
        self.supply_button.pack(side="left")

        label(report, "Продажи", size=16, bold=True).pack(anchor="w")
        self.sales_text = tk.StringVar(root)
        label(report, variable=self.sales_text).pack(anchor="w", pady=6)
        label(report, "Чеки", size=13, bold=True).pack(anchor="w")
        history = tk.Frame(report, bg=CARD)
        history.pack(fill="both", expand=True, pady=4)
        self.receipts = ttk.Treeview(history, columns=("number", "drink", "cups", "price", "total"),
                                     show="headings", height=5, selectmode="browse")
        for key, name, width in zip(self.receipts["columns"], ("№", "Напиток", "Чашек", "Цена", "Сумма"),
                                    (45, 135, 65, 80, 90)):
            self.receipts.heading(key, text=name)
            self.receipts.column(key, width=width, minwidth=40, anchor="center")
        scroll = ttk.Scrollbar(history, orient="vertical", command=self.receipts.yview)
        self.receipts.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.receipts.pack(fill="both", expand=True)
        self.refresh()
        self.refresh_receipts()
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())

    def page(self, name):
        page = tk.Frame(self.tabs, bg=CARD, padx=18, pady=12)
        self.tabs.add(page, text=name)
        return page

    def notify(self, message, *, error=False):
        self.message_text.set(message)
        self.message_label.configure(fg=ERROR if error else SUCCESS)

    def refresh_recipe(self):
        key = self.recipe_keys[self.recipe.current()]
        recipe = RECIPES[key]
        self.recipe_text.set(f"{recipe.describe()}\nЦена чашки {money(recipe.price)}"
                             f"   ·   Доступно чашек {self.shop.available_cups(key)}")

    def refresh(self):
        self.budget_text.set(money(self.shop.budget))
        for key, item in INGREDIENTS.items():
            self.stock_text[key].set(f"{self.shop.stock[key]} {item.unit}")
        order = self.shop.current_order
        self.order_text.set(f"{RECIPES[order.drink].name}  ·  {order.quantity} шт.  ·  {money(order.total)}"
                            if order else "Свободная стойка")
        self.invite_button.configure(state="disabled" if order else "normal")
        for action in (self.serve_button, self.decline_button):
            action.configure(state="normal" if order else "disabled")
        self.refresh_recipe()
        shop = self.shop
        lines = [f"Обслужено заказов {shop.served_orders}   ·   Продано чашек {shop.sold_cups}",
                 f"Выручка {money(shop.revenue)}   ·   Закупки {money(shop.purchase_expenses)}",
                 f"Денежный результат {money(shop.cash_result)}", ""]
        for key, sale in shop.sales.items():
            lines.append(f"{RECIPES[key].name}   ·   {sale.cups} шт.   ·   {money(sale.revenue)}")
        self.sales_text.set("\n".join(lines))

    def append_receipt(self, receipt):
        self.receipts.insert("", "end", values=(receipt.number, receipt.drink_name, receipt.quantity,
                                                money(receipt.unit_price), money(receipt.total)))

    def refresh_receipts(self):
        self.receipts.delete(*self.receipts.get_children())
        for receipt in self.shop.receipts:
            self.append_receipt(receipt)

    def buy(self, ingredient):
        try:
            cost = self.shop.buy(ingredient, 1)
        except ValueError as error:
            self.notify(str(error), error=True)
            return
        self.refresh()
        self.notify(f"{INGREDIENTS[ingredient].name} на складе. Потрачено {money(cost)}.")

    def invite(self):
        self.shop.invite_visitor()
        self.refresh()
        self.notify("Заказ принят.")

    def serve(self):
        try:
            total = self.shop.serve_order()
        except ValueError as error:
            self.notify(str(error), error=True)
            return
        self.append_receipt(self.shop.receipts[-1])
        self.refresh()
        self.notify(f"Заказ выдан. Получено {money(total)}.")

    def decline(self):
        if messagebox.askyesno("Отклонить заказ?", self.order_text.get(), parent=self.root):
            self.shop.decline_order()
            self.refresh()
            self.notify("Заказ отклонён. Можно пригласить следующего гостя.")

    def batch(self):
        try:
            quantity = int(self.quantity.get())
        except ValueError:
            raise ValueError("Введите положительное целое количество чашек.") from None
        return self.recipe_keys[self.recipe.current()], quantity

    def prepare(self):
        try:
            drink, quantity = self.batch()
            self.shop.prepare_drink(drink, quantity)
        except ValueError as error:
            self.notify(str(error), error=True)
            return
        self.refresh()
        self.notify(f"Приготовлено для тренировки: {RECIPES[drink].name}, чашек {quantity}.")

    def purchase_plan(self):
        try:
            drink, quantity = self.batch()
            plan = self.shop.plan_purchase(drink, quantity)
            lines = [f"{INGREDIENTS[key].name} · {need.packages} уп. · {money(need.cost)}"
                     for key, need in plan.items() if need.packages]
            if not lines:
                self.notify("Ингредиентов на всю партию хватает.")
                return
            total = sum(need.cost for need in plan.values())
            if not messagebox.askyesno("Купить ингредиенты?", "\n".join(lines + [f"Итого {money(total)}"]),
                                       parent=self.root):
                return
            self.shop.buy_missing(drink, quantity)
        except ValueError as error:
            self.notify(str(error), error=True)
            return
        self.refresh()
        self.notify(f"Ингредиенты куплены на {money(total)}.")

    def save(self):
        try:
            overwrite = self.save_path.exists()
            if overwrite and not messagebox.askyesno("Сохранение", "Перезаписать сохранённую игру?",
                                                      parent=self.root):
                return False
            save_game(self.shop, self.save_path, overwrite=overwrite)
        except (ValueError, OSError) as error:
            self.notify(f"Не удалось сохранить игру. {error}", error=True)
            return False
        self.saved_shop = deepcopy(self.shop)
        self.notify("Игра сохранена.")
        return True

    def load(self, *, backup=False, confirm=True):
        if confirm and not messagebox.askyesno("Загрузка", "Заменить текущую игру сохранённой?",
                                               parent=self.root):
            return
        try:
            restored = load_game(backup_path(self.save_path) if backup else self.save_path)
        except (ValueError, OSError) as error:
            self.notify(f"Не удалось загрузить игру. {error}", error=True)
            return
        self.shop = restored
        self.saved_shop = deepcopy(restored)
        self.refresh()
        self.refresh_receipts()
        self.notify("Резервная копия загружена." if backup else "Игра загружена.")

    def offer_continue(self):
        if self.save_path.is_file() and messagebox.askyesno(
                "Моя кофейня", "Продолжить сохранённую игру?", parent=self.root):
            self.load(confirm=False)

    def close(self):
        if self.shop != self.saved_shop:
            choice = messagebox.askyesnocancel("Выход", "Сохранить изменения перед выходом?", parent=self.root)
            if choice is None or (choice and not self.save()):
                return
        self.root.destroy()


def main():
    root = tk.Tk()
    app = CoffeeShopApp(root)
    app.offer_continue()
    root.mainloop()


if __name__ == "__main__":
    main()
