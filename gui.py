"""Первое отдельное окно кофейни. Запуск: python gui.py."""

import tkinter as tk

from main import CoffeeShop, INGREDIENTS


BACKGROUND = "#F5EFE6"
CARD = "#FFFCF6"
INK = "#3D2B23"
MUTED = "#705B4B"
ACCENT = "#734932"
SUCCESS = "#346044"
ERROR = "#9B302D"


class CoffeeShopApp:
    def __init__(self, root: tk.Tk, shop: CoffeeShop | None = None):
        self.root = root
        self.shop = CoffeeShop() if shop is None else shop
        root.title("Coffee Shop Simulator — Моя кофейня")
        root.geometry("840x650")
        root.minsize(760, 620)
        root.configure(bg=BACKGROUND)

        content = tk.Frame(root, bg=BACKGROUND, padx=32, pady=26)
        content.pack(fill="both", expand=True)
        self.label(content, "МОЯ КОФЕЙНЯ", 11, MUTED, bold=True).pack(anchor="w")
        self.label(content, "Хороший кофе начинается с запасов", 24, bold=True).pack(
            anchor="w", pady=(6, 8)
        )
        self.label(content, "Пополните полки и следите за бюджетом кофейни.", 12, MUTED).pack(anchor="w")

        wallet = tk.Frame(content, bg=ACCENT, padx=22, pady=16)
        wallet.pack(fill="x", pady=(24, 20))
        self.label(wallet, "БЮДЖЕТ КОФЕЙНИ", 10, "#F4DECB", bg=ACCENT).pack(anchor="w")
        self.budget_text = tk.StringVar(root)
        tk.Label(wallet, textvariable=self.budget_text, bg=ACCENT, fg="#FFFFFF",
                 font=("Segoe UI", 28, "bold")).pack(anchor="w")

        self.label(content, "Ингредиенты", 16, bold=True).pack(anchor="w", pady=(0, 10))
        shelves = tk.Frame(content, bg=BACKGROUND)
        shelves.pack(fill="x")
        self.stock_text = {}
        self.buy_buttons = {}
        for column, (key, item) in enumerate(INGREDIENTS.items()):
            shelves.columnconfigure(column, weight=1, uniform="ingredient")
            card = tk.Frame(shelves, bg=CARD, padx=20, pady=18,
                            highlightbackground="#DDCDBB", highlightthickness=1)
            card.grid(row=0, column=column, sticky="nsew",
                      padx=(0, 8) if column == 0 else (8, 0))
            self.label(card, item.name, 17, bold=True, bg=CARD).pack(anchor="w")
            value = tk.StringVar(root)
            self.stock_text[key] = value
            tk.Label(card, textvariable=value, bg=CARD, fg=INK,
                     font=("Segoe UI", 22, "bold")).pack(anchor="w", pady=(8, 4))
            self.label(card, f"Упаковка: {item.package}", 11, MUTED, bg=CARD).pack(anchor="w")
            button = tk.Button(
                card, text=f"Купить 1 шт. · {item.price} ₽",
                command=lambda ingredient=key: self.buy(ingredient),
                bg=ACCENT, fg="white", activebackground="#563523", activeforeground="white",
                font=("Segoe UI", 12, "bold"), relief="flat", cursor="hand2",
                padx=12, pady=10, takefocus=True,
            )
            button.pack(fill="x", pady=(16, 0))
            self.buy_buttons[key] = button

        self.message_text = tk.StringVar(root, "Выберите ингредиент. Один клик — одна упаковка.")
        self.message_label = tk.Label(
            content, textvariable=self.message_text, bg=BACKGROUND, fg=MUTED,
            font=("Segoe UI", 11), anchor="w", justify="left", wraplength=680,
        )
        self.message_label.pack(fill="x", pady=(18, 8))
        self.label(content, "В этой версии окна прогресс не сохраняется.\n"
                   "Посетители, напитки и сохранения пока доступны в консольной игре.",
                   10, MUTED).pack(anchor="w", side="bottom", pady=(8, 0))
        self.refresh()
        # Учитывать системный масштаб шрифтов Windows, чтобы сообщения не обрезались.
        root.update_idletasks()
        width = max(840, root.winfo_reqwidth())
        height = max(650, root.winfo_reqheight())
        root.geometry(f"{width}x{height}")
        root.minsize(width, height)

    @staticmethod
    def label(parent, text, size, color=INK, *, bold=False, bg=BACKGROUND):
        return tk.Label(parent, text=text, bg=bg, fg=color, justify="left",
                        font=("Segoe UI", size, "bold" if bold else "normal"))

    def refresh(self) -> None:
        self.budget_text.set(f"{self.shop.budget:,} ₽".replace(",", " "))
        for key, item in INGREDIENTS.items():
            self.stock_text[key].set(f"{self.shop.stock[key]} {item.unit}")

    def buy(self, ingredient: str) -> None:
        try:
            cost = self.shop.buy(ingredient, 1)
        except ValueError as error:
            self.message_text.set(str(error))
            self.message_label.configure(fg=ERROR)
        else:
            self.message_text.set(f"{INGREDIENTS[ingredient].name}: куплена одна упаковка за {cost} ₽.")
            self.message_label.configure(fg=SUCCESS)
        self.refresh()


def main() -> None:
    root = tk.Tk()
    CoffeeShopApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
