"""Симулятор кофейни: закупка ингредиентов и приготовление напитков."""

from dataclasses import asdict, dataclass, field, fields
import json
import os
from pathlib import Path
import tempfile


SAVE_PATH = Path(__file__).resolve().parent / "saves" / "progress.json"
SAVE_VERSION = 1


@dataclass(frozen=True)
class Ingredient:
    name: str
    package: str
    price: int
    amount: int
    unit: str


# Все суммы указаны в целых рублях, ингредиенты покупаются упаковками.
# Запасы хранятся в граммах для кофе и миллилитрах для молока.
INGREDIENTS = {
    "coffee": Ingredient("Кофе", "пачка 250 г", 300, 250, "г"),
    "milk": Ingredient("Молоко", "пакет 1 л", 100, 1000, "мл"),
}
ESPRESSO_COFFEE_GRAMS = 18
LATTE_COFFEE_GRAMS = 18
LATTE_MILK_ML = 200


@dataclass(frozen=True)
class Recipe:
    name: str
    coffee_grams: int
    price: int
    milk_ml: int = 0

    def __post_init__(self) -> None:
        if type(self.price) is not int or self.price <= 0:
            raise ValueError("Цена напитка должна быть положительным целым числом рублей.")

    def requirements(self) -> dict[str, int]:
        amounts = {"coffee": self.coffee_grams, "milk": self.milk_ml}
        return {key: amount for key, amount in amounts.items() if amount > 0}

    def describe(self) -> str:
        return ", ".join(
            f"{INGREDIENTS[item].name.lower()}: {amount} {INGREDIENTS[item].unit}"
            for item, amount in self.requirements().items()
        )


# Порядок каталога сохраняет пункты меню: 4 — эспрессо, 5 — латте, 6 — капучино.
RECIPES = {
    "espresso": Recipe("Эспрессо", ESPRESSO_COFFEE_GRAMS, price=120),
    "latte": Recipe("Латте", LATTE_COFFEE_GRAMS, price=200, milk_ml=LATTE_MILK_ML),
    "cappuccino": Recipe("Капучино", 18, price=180, milk_ml=120),
}


def required_ingredients(drink: str, quantity: int) -> dict[str, int]:
    if drink not in RECIPES:
        raise ValueError("Неизвестный напиток.")
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("Введите положительное целое количество чашек.")
    return {
        ingredient: amount * quantity
        for ingredient, amount in RECIPES[drink].requirements().items()
    }


@dataclass(frozen=True)
class PurchaseNeed:
    missing: int
    packages: int
    cost: int


@dataclass(frozen=True)
class Order:
    drink: str
    quantity: int

    def __post_init__(self) -> None:
        required_ingredients(self.drink, self.quantity)

    @property
    def total(self) -> int:
        return RECIPES[self.drink].price * self.quantity


@dataclass
class DrinkSales:
    cups: int = 0
    revenue: int = 0


@dataclass(frozen=True)
class Receipt:
    number: int
    drink: str
    drink_name: str
    quantity: int
    unit_price: int

    @property
    def total(self) -> int:
        return self.unit_price * self.quantity


@dataclass
class CoffeeShop:
    budget: int = 3000
    stock: dict[str, int] = field(
        default_factory=lambda: {key: 0 for key in INGREDIENTS}
    )
    current_order: Order | None = None
    visitors_invited: int = 0
    revenue: int = 0
    served_orders: int = 0
    purchase_expenses: int = 0
    sales: dict[str, DrinkSales] = field(
        default_factory=lambda: {key: DrinkSales() for key in RECIPES}
    )
    receipts: list[Receipt] = field(default_factory=list)

    def show_receipts(self) -> None:
        if not self.receipts:
            print("История продаж пуста. Пока нет успешно обслуженных заказов.")
            return
        print("\nИстория успешно обслуженных заказов текущей игры:")
        for receipt in self.receipts:
            print(
                f"Чек №{receipt.number}: {receipt.drink_name}, чашек: {receipt.quantity}; "
                f"цена за чашку: {receipt.unit_price} руб.; итог: {receipt.total} руб."
            )

    @property
    def sold_cups(self) -> int:
        return sum(sale.cups for sale in self.sales.values())

    @property
    def cash_result(self) -> int:
        return self.revenue - self.purchase_expenses

    def show_sales(self) -> None:
        print("\nСтатистика продаж текущей игры:")
        print(f"Обслужено заказов: {self.served_orders}")
        print(f"Продано чашек: {self.sold_cups}")
        print(f"Выручка (валовые продажи, не прибыль): {self.revenue} руб.")
        print(f"Расходы на закупки: {self.purchase_expenses} руб.")
        print(f"Денежный результат сессии (выручка минус закупки): {self.cash_result} руб.")
        print("Это не бухгалтерская прибыль: часть ингредиентов может оставаться на складе.")
        for key, recipe in RECIPES.items():
            sale = self.sales[key]
            print(f"{recipe.name}: чашек — {sale.cups}, выручка — {sale.revenue} руб.")

    def invite_visitor(self) -> Order:
        """Пригласить посетителя по предсказуемому циклу без замены заказа."""
        if self.current_order is not None:
            raise ValueError("Уже есть незавершённый заказ. Новый посетитель пока не приглашён.")
        drinks = tuple(RECIPES)
        order = Order(
            drinks[self.visitors_invited % len(drinks)],
            self.visitors_invited % 3 + 1,
        )
        self.current_order = order
        self.visitors_invited += 1
        return order

    def show_order(self) -> None:
        if self.current_order is None:
            print("Текущего заказа нет. Пригласите посетителя через пункт 11.")
            return
        order = self.current_order
        print(f"Текущий заказ: {RECIPES[order.drink].name}, чашек: {order.quantity}.")
        print(f"Цена за чашку: {RECIPES[order.drink].price} руб. Сумма заказа: {order.total} руб.")
        print("Заказ ожидает обслуживания. Для приготовления и продажи выберите пункт 13.")

    def decline_order(self) -> Order:
        """Отклонить заказ без изменения ресурсов и успешных продаж."""
        if self.current_order is None:
            raise ValueError("Текущего заказа нет. Пригласите посетителя через пункт 11.")
        order = self.current_order
        self.current_order = None
        return order

    def serve_order(self) -> int:
        """Приготовить весь заказ и получить оплату ровно один раз."""
        if self.current_order is None:
            raise ValueError("Текущего заказа нет. Пригласите посетителя через пункт 11.")
        order = self.current_order
        recipe = RECIPES[order.drink]
        receipt = Receipt(
            self.served_orders + 1, order.drink, recipe.name, order.quantity, recipe.price
        )
        total = receipt.total
        self.prepare_drink(order.drink, order.quantity)
        self.budget += total
        self.revenue += total
        self.served_orders += 1
        self.sales[order.drink].cups += order.quantity
        self.sales[order.drink].revenue += total
        self.receipts.append(receipt)
        self.current_order = None
        return total

    def buy(self, ingredient: str, quantity: int) -> int:
        """Купить упаковки и вернуть стоимость; при ошибке сохранить состояние."""
        if ingredient not in INGREDIENTS:
            raise ValueError("Неизвестный ингредиент.")
        if type(quantity) is not int or quantity <= 0:
            raise ValueError("Введите положительное целое количество упаковок.")
        item = INGREDIENTS[ingredient]
        cost = item.price * quantity
        if cost > self.budget:
            raise ValueError(
                f"Недостаточно денег: нужно {cost} руб., доступно {self.budget} руб."
            )
        self.budget -= cost
        self.stock[ingredient] += item.amount * quantity
        self.purchase_expenses += cost
        return cost

    def prepare_drink(self, drink: str, quantity: int = 1) -> None:
        """Проверить всю партию перед списанием; по умолчанию готовить чашку."""
        requirements = required_ingredients(drink, quantity)
        for ingredient, amount in requirements.items():
            if self.stock[ingredient] < amount:
                item = INGREDIENTS[ingredient]
                name = {"coffee": "кофе", "milk": "молока"}[ingredient]
                raise ValueError(
                    f"Недостаточно {name}: нужно {amount} {item.unit}, "
                    f"в запасе {self.stock[ingredient]} {item.unit}. "
                    f"Купите {item.name.lower()}."
                )
        for ingredient, amount in requirements.items():
            self.stock[ingredient] -= amount

    def prepare_espresso(self) -> None:
        self.prepare_drink("espresso")

    def prepare_latte(self) -> None:
        self.prepare_drink("latte")

    def plan_purchase(self, drink: str, quantity: int = 1) -> dict[str, PurchaseNeed]:
        """Рассчитать только недостающие упаковки, не совершая покупок."""
        plan = {}
        for ingredient, amount in required_ingredients(drink, quantity).items():
            item = INGREDIENTS[ingredient]
            missing = max(0, amount - self.stock[ingredient])
            packages = (missing + item.amount - 1) // item.amount
            plan[ingredient] = PurchaseNeed(missing, packages, packages * item.price)
        return plan

    def buy_missing(self, drink: str, quantity: int = 1) -> int:
        """Купить весь план после проверки общей суммы; вернуть стоимость."""
        plan = self.plan_purchase(drink, quantity)
        total = sum(need.cost for need in plan.values())
        if total > self.budget:
            raise ValueError(
                f"Недостаточно денег: нужно {total} руб., доступно {self.budget} руб."
            )
        for ingredient, need in plan.items():
            self.stock[ingredient] += need.packages * INGREDIENTS[ingredient].amount
        self.budget -= total
        self.purchase_expenses += total
        return total

    def show_purchase_plan(self, drink: str, quantity: int) -> int:
        plan = self.plan_purchase(drink, quantity)
        print(f"\nПлан закупки: {RECIPES[drink].name}, чашек: {quantity}.")
        for ingredient, need in plan.items():
            item = INGREDIENTS[ingredient]
            print(
                f"{item.name}: не хватает {need.missing} {item.unit}; "
                f"купить упаковок ({item.package}): {need.packages}; "
                f"стоимость: {need.cost} руб."
            )
        total = sum(need.cost for need in plan.values())
        print(f"Общая стоимость закупки: {total} руб. Бюджет: {self.budget} руб.")
        if total <= self.budget:
            print("Бюджета хватает.")
        else:
            print(f"Бюджета не хватает: нужно ещё {total - self.budget} руб.")
        print("Это только расчёт: покупки не выполнены, запасы и бюджет не изменены.")
        return total

    def available_cups(self, drink: str) -> int:
        """Сколько чашек одного напитка можно приготовить из текущих запасов."""
        if drink not in RECIPES:
            raise ValueError("Неизвестный напиток.")
        return min(
            self.stock[ingredient] // amount
            for ingredient, amount in RECIPES[drink].requirements().items()
        )

    def show_recipes(self) -> None:
        print("\nРецепты и доступные чашки:")
        for key, recipe in RECIPES.items():
            print(
                f"{recipe.name} — на чашку: {recipe.describe()}; "
                f"доступно чашек: {self.available_cups(key)}; цена: {recipe.price} руб."
            )
        print("Каждый расчёт отдельный: напитки используют общие запасы.")

    def show_status(self) -> None:
        print(f"\nБюджет: {self.budget} руб.")
        for key, item in INGREDIENTS.items():
            print(f"{item.name}: {self.stock[key]} {item.unit}")
        print(f"Выручка (валовые продажи, не прибыль): {self.revenue} руб.")


def _record(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError("Неверная структура сохранения.")
    return value


def _number(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError("В сохранении нужны целые неотрицательные числа (количества и цены — положительные).")
    return value


def game_from_data(data) -> CoffeeShop:
    """Проверить всё сохранение и создать независимую игру."""
    _record(data, ("version", "state"))
    if type(data["version"]) is not int or data["version"] != SAVE_VERSION:
        raise ValueError("Неизвестная версия сохранения.")
    state = _record(data["state"], (item.name for item in fields(CoffeeShop)))
    scalar_names = ("budget", "visitors_invited", "revenue", "served_orders", "purchase_expenses")
    values = {name: _number(state[name]) for name in scalar_names}
    stock = _record(state["stock"], INGREDIENTS)
    values["stock"] = {key: _number(amount) for key, amount in stock.items()}
    order = state["current_order"]
    if order is not None:
        _record(order, ("drink", "quantity"))
        if type(order["drink"]) is not str or order["drink"] not in RECIPES:
            raise ValueError("Неизвестный напиток в заказе.")
        order = Order(order["drink"], _number(order["quantity"], 1))
    values["current_order"] = order
    sales = _record(state["sales"], RECIPES)
    values["sales"] = {}
    for key, sale in sales.items():
        _record(sale, ("cups", "revenue"))
        values["sales"][key] = DrinkSales(_number(sale["cups"]), _number(sale["revenue"]))
    if type(state["receipts"]) is not list:
        raise ValueError("Неверная история чеков.")
    receipts = []
    totals = {key: DrinkSales() for key in RECIPES}
    for index, raw in enumerate(state["receipts"], start=1):
        _record(raw, (item.name for item in fields(Receipt)))
        if (_number(raw["number"], 1) != index
                or type(raw["drink"]) is not str or raw["drink"] not in RECIPES
                or type(raw["drink_name"]) is not str or not raw["drink_name"].strip()):
            raise ValueError("Неверные данные чека.")
        receipt = Receipt(index, raw["drink"], raw["drink_name"],
                          _number(raw["quantity"], 1), _number(raw["unit_price"], 1))
        receipts.append(receipt)
        totals[receipt.drink].cups += receipt.quantity
        totals[receipt.drink].revenue += receipt.total
    if (values["served_orders"] != len(receipts)
            or values["revenue"] != sum(receipt.total for receipt in receipts)
            or values["sales"] != totals
            or values["visitors_invited"] < len(receipts) + (order is not None)):
        raise ValueError("Статистика сохранения не согласуется с заказами и чеками.")
    values["receipts"] = receipts
    return CoffeeShop(**values)


def backup_path(path) -> Path:
    return Path(path).with_suffix(".backup.json")


def _stage_save(path: Path, data, *, raw=False) -> Path:
    """Подготовить файл полностью до замены основного файла или копии."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb" if raw else "w",
                                         **({} if raw else {"encoding": "utf-8"}), dir=path.parent,
                                         prefix=".progress-", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            if raw:
                handle.write(data)
            else:
                json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        return temporary
    except BaseException:
        if temporary is not None and temporary.exists():
            temporary.unlink()
        raise


def save_game(shop: CoffeeShop, path=SAVE_PATH, *, overwrite=False) -> None:
    """Сохранить JSON и предыдущую корректную версию с откатом при ошибке."""
    path = Path(path)
    data = {"version": SAVE_VERSION, "state": asdict(shop)}
    game_from_data(data)
    exists = path.exists()
    if exists and not overwrite:
        raise FileExistsError("Сохранение уже существует. Нужно подтверждение перезаписи.")
    previous = None
    if exists:
        try:
            load_game(path)
        except ValueError:
            # Некорректный основной файл не должен портить последнюю исправную копию.
            pass
        else:
            previous = path.read_bytes()
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = backup_path(path)
    staged = []
    try:
        new_save = _stage_save(path, data)
        staged.append(new_save)
        if previous is not None:
            old_backup = None
            if backup.exists():
                old_backup = _stage_save(path, backup.read_bytes(), raw=True)
                staged.append(old_backup)
            new_backup = _stage_save(path, previous, raw=True)
            staged.append(new_backup)
            os.replace(new_backup, backup)
            try:
                os.replace(new_save, path)
            except BaseException:
                if old_backup is not None:
                    try:
                        os.replace(old_backup, backup)
                    except OSError as error:
                        # При повторной ошибке диска не удалять единственную старую копию.
                        staged.remove(old_backup)
                        raise OSError(f"Откат копии не выполнен. Прежняя копия сохранена в {old_backup}") from error
                else:
                    backup.unlink()
                raise
        else:
            os.replace(new_save, path)
    finally:
        for temporary in staged:
            if temporary.exists():
                temporary.unlink()


def load_game(path=SAVE_PATH) -> CoffeeShop:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError("Файл сохранения не найден.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError, RecursionError) as error:
        raise ValueError("Файл сохранения повреждён: нужен корректный JSON в UTF-8.") from error
    return game_from_data(data)


def save_with_confirmation(shop: CoffeeShop) -> bool:
    """Общий сценарий ручного сохранения и сохранения при выходе."""
    try:
        overwrite = SAVE_PATH.exists()
        print(f"Файл сохранения: {SAVE_PATH}")
        if overwrite and input('Перезаписать сохранение? Введите «да»: ').strip().lower() != "да":
            print("Сохранение отменено.")
            return False
        save_game(shop, SAVE_PATH, overwrite=overwrite)
    except (OSError, ValueError) as error:
        print(f"Не удалось сохранить игру: {error}")
        return False
    print("Игра сохранена.")
    return True


def start_game() -> CoffeeShop:
    """Предложить продолжение, только если файл уже существует."""
    try:
        exists = SAVE_PATH.exists()
    except OSError as error:
        print(f"Не удалось проверить сохранение: {error}. Начата новая игра.")
        return CoffeeShop()
    if not exists:
        return CoffeeShop()
    print(f"Найдено сохранение: {SAVE_PATH}")
    while True:
        choice = input("1 — Продолжить сохранённую игру; 2 — Начать новую: ").strip()
        if choice == "2":
            print("Начата новая игра. Прежнее сохранение не изменено.")
            return CoffeeShop()
        if choice == "1":
            try:
                loaded = load_game(SAVE_PATH)
            except (OSError, ValueError) as error:
                print(f"Не удалось продолжить игру: {error}. Начата новая игра; файл не изменён.")
                return CoffeeShop()
            print("Сохранённая игра продолжена.")
            return loaded
        print("Выберите 1 или 2.")


def main(shop: CoffeeShop | None = None) -> None:
    print("Добро пожаловать в Coffee Shop Simulator!")
    if shop is None:
        try:
            shop = start_game()
        except (EOFError, KeyboardInterrupt):
            print("\nЗапуск отменён. Сохранение не изменено.")
            return
    saved_state = asdict(shop)
    drink_choices = {str(number): key for number, key in enumerate(RECIPES, start=4)}
    shop.show_status()
    try:
        while True:
            print("\n1 — Бюджет и запасы")
            for number, item in enumerate(
                INGREDIENTS.values(), start=2
            ):
                print(
                    f"{number} — Купить: {item.name}, {item.package} "
                    f"— {item.price} руб."
                )
            for number, key in drink_choices.items():
                recipe = RECIPES[key]
                print(f"{number} — Приготовить {recipe.name.lower()} (расход: {recipe.describe()})")
            print("7 — Рецепты и доступные чашки")
            print("8 — Приготовить несколько чашек одного напитка")
            print("9 — Рассчитать закупку под напиток")
            print("10 — Купить недостающие ингредиенты под напиток")
            print("11 — Пригласить посетителя")
            print("12 — Посмотреть текущий заказ")
            print("13 — Приготовить и продать текущий заказ")
            print("14 — Статистика продаж")
            print("15 — Отказаться от текущего заказа")
            print("16 — История чеков")
            print("17 — Сохранить игру")
            print("18 — Загрузить игру")
            print("19 — Загрузить резервную копию")
            print("0 — Выход")
            choice = input("Выберите действие: ").strip()
            if choice == "0":
                if asdict(shop) == saved_state:
                    break
                print("Есть несохранённые изменения.")
                print("1 — Сохранить и выйти; 2 — Выйти без сохранения; 3 — Остаться в игре")
                answer = input("Действие при выходе (1/2/3): ").strip()
                if answer == "2":
                    break
                if answer == "1" and save_with_confirmation(shop):
                    break
                print("Вы остались в игре.")
                continue
            if choice == "17":
                if save_with_confirmation(shop):
                    saved_state = asdict(shop)
                continue
            if choice in ("18", "19"):
                source = SAVE_PATH if choice == "18" else backup_path(SAVE_PATH)
                print(f"Файл сохранения: {source}")
                if input('Заменить текущий прогресс сохранённой игрой? Введите «да»: ').strip().lower() != "да":
                    print("Загрузка отменена. Текущая игра сохранена в памяти.")
                    continue
                try:
                    loaded = load_game(source)
                except (OSError, ValueError) as error:
                    print(f"Не удалось загрузить игру: {error}. Текущая игра не изменена.")
                else:
                    shop = loaded
                    saved_state = asdict(shop)
                    print("Игра загружена.")
                    shop.show_status()
                continue
            if choice == "1":
                shop.show_status()
                continue
            if choice == "7":
                shop.show_recipes()
                continue
            if choice == "11":
                try:
                    shop.invite_visitor()
                except ValueError as error:
                    print(error)
                else:
                    print("Посетитель пришёл!")
                    shop.show_order()
                continue
            if choice == "12":
                shop.show_order()
                continue
            if choice == "14":
                shop.show_sales()
                continue
            if choice == "16":
                shop.show_receipts()
                continue
            if choice == "15":
                shop.show_order()
                if shop.current_order is None:
                    continue
                answer = input('Отказаться от этого заказа? Введите «да»: ')
                if answer.strip().lower() != "да":
                    print("Отказ не подтверждён. Текущий заказ сохранён.")
                    continue
                shop.decline_order()
                print("Заказ отклонён без оплаты и списания ингредиентов. Можно пригласить следующего посетителя.")
                continue
            if choice == "13":
                try:
                    total = shop.serve_order()
                except ValueError as error:
                    print(error)
                else:
                    print(f"Заказ выполнен! Получено: {total} руб. Можно пригласить следующего посетителя.")
                    shop.show_status()
                continue
            if choice in ("8", "9", "10"):
                print("Выберите напиток:")
                for number, key in drink_choices.items():
                    print(f"{number} — {RECIPES[key].name}")
                drink_key = drink_choices.get(input("Номер напитка: ").strip())
                if drink_key is None:
                    print("Неизвестный напиток. Выберите номер из списка.")
                    continue
                try:
                    quantity = int(input("Количество чашек: "))
                except ValueError:
                    print("Введите положительное целое количество чашек.")
                    continue
                try:
                    if choice in ("9", "10"):
                        total = shop.show_purchase_plan(drink_key, quantity)
                        if choice == "9":
                            continue
                        if total == 0:
                            print("Ингредиентов достаточно. Покупка не требуется.")
                            continue
                        if total > shop.budget:
                            print("Закупка не выполнена: недостаточно денег на весь план.")
                            continue
                        answer = input('Подтвердить покупку всех упаковок? Введите «да»: ')
                        if answer.strip().lower() != "да":
                            print("Закупка отменена. Бюджет и запасы не изменены.")
                            continue
                        cost = shop.buy_missing(drink_key, quantity)
                        print(f"Закупка выполнена. Потрачено: {cost} руб. Напитки не приготовлены.")
                        shop.show_status()
                        continue
                    shop.prepare_drink(drink_key, quantity)
                except ValueError as error:
                    print(error)
                else:
                    print(
                        f"Партия готова: {RECIPES[drink_key].name}, чашек: {quantity}. "
                        "Учебное приготовление без продажи; заказ не завершён."
                    )
                    shop.show_status()
                continue
            if choice in drink_choices:
                drink_key = drink_choices[choice]
                try:
                    shop.prepare_drink(drink_key)
                except ValueError as error:
                    print(error)
                else:
                    drink = RECIPES[drink_key].name
                    print(f"{drink} готов! Учебное приготовление без продажи; заказ не завершён.")
                    shop.show_status()
                continue
            ingredient = {"2": "coffee", "3": "milk"}.get(choice)
            if ingredient is None:
                options = ", ".join(["0", "1", "2", "3", *drink_choices, "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"])
                print(f"Выберите пункт меню: {options}.")
                continue
            try:
                quantity = int(input("Количество упаковок: "))
            except ValueError:
                print("Введите положительное целое количество упаковок.")
                continue
            try:
                cost = shop.buy(ingredient, quantity)
            except ValueError as error:
                print(error)
            else:
                print(f"Покупка выполнена. Потрачено: {cost} руб.")
                shop.show_status()
    except (EOFError, KeyboardInterrupt):
        print()
    print("До встречи! Несохранённые изменения не записываются автоматически.")


if __name__ == "__main__":
    main()
