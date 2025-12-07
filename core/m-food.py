import asyncio
import csv
import re
from datetime import datetime
from playwright.async_api import async_playwright

nutrition = {
    'prosto': "text='Просто'",
    'lite': "text='Lite'",
    'travel': "text='Travel'",
}

number_of_receptions_prosto = {
    '3_meals': "//*[@id='desktop-count-dish']/div/div[1]/button",
    '4_meals': "//*[@id='desktop-count-dish']/div/div[2]/button",
    '5_meals': "//*[@id='desktop-count-dish']/div/div[3]/button",
    '6_meals': "//*[@id='desktop-count-dish']/div/div[4]/button",
}

number_of_receptions_hit = {
    '4_meals': "text='4 приема'",
    '5_meals_1200': "text='1200'",
    '5_meals_2000': "text='1500'",
    '6_meals': "text='6 приемов'",
}

number_of_receptions_pro = {
    '3_meals': "text='3 приема'",
    '4_meals': "text='4 приема'",
    '5_meals_1500': "text='1500'",
}

number_of_days = {
    '2_day': "div.two_day_program .main",
    '5_day': "div.five_day_program .main",
    '6_day': "div.six_day_program .main",
    '12_day': "div.twelve_day_program .main",
    '30_day': "div.thirty_day_program .main",
}

number_of_days_prosto = {
    '3_day': '//*[@id="menu"]/div[2]/div/div/div[2]/div[1]/div[1]/div/div/div/button[1]',
    '6_day': '//*[@id="menu"]/div[2]/div/div/div[2]/div[1]/div[1]/div/div/div/button[2]',
    '30_day': '//*[@id="menu"]/div[2]/div/div/div[2]/div[1]/div[1]/div/div/div/button[3]'
}


class LevelKitchen:
    def __init__(self):
        self.url = "https://spb.m-food.ru/"
        self.playwright = None
        self.browser = None
        self.page = None
        self.results = []  # для сбора данных

    async def open_page(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=False)
        self.page = await self.browser.new_page()
        await self.page.goto(self.url)

    async def click(self, locator: str) -> bool:
        element = self.page.locator(locator)
        try:
            await element.wait_for(state="visible", timeout=200)
            await element.click()
            await self.page.wait_for_timeout(500)
            return True
        except TimeoutError:
            return False

    async def extract_order_info(self, nutrition_type: str, meals: str, days: str):
        try:
            # --- Извлекаем информацию о программе ---
            # Предположим, что активная программа имеет класс "active" или выделена стилем
            active_program_locator = self.page.locator("//*[@class='programs__program active']")
            print(active_program_locator.text)
            program_name = ""
            if await active_program_locator.count() > 0:
                program_name = (await active_program_locator.text_content()).strip()
                # Убираем подзаголовок, если есть (например, "еда по калориям")
                program_name = program_name.split('\n')[0] if '\n' in program_name else program_name
            else:
                # Если нет активной, берем первую доступную
                program_locator = self.page.locator("div.first__row div.col-2 button").first
                if await program_locator.count() > 0:
                    program_name = (await program_locator.text_content()).strip().split('\n')[0]

            # Калории не указаны явно на скриншоте. Можно оставить пустым или взять из описания.
            calories = ""

            # --- Извлекаем количество дней ---
            # Берем значение из активной кнопки выбора дней
            active_day_button = self.page.locator("div.select-days button.active")
            days_count = ""
            if await active_day_button.count() > 0:
                day_text = await active_day_button.text_content()
                days_count_match = re.search(r'(\d+)', day_text)
                if days_count_match:
                    days_count = days_count_match.group(1)

            # --- Извлекаем цену за день ---
            daily_price = ""
            if await active_day_button.count() > 0:
                price_text = await active_day_button.text_content()
                # Ищем цену в формате "XXX ₽/день"
                daily_price_match = re.search(r'(\d+[\s\u00A0]*\d*)\s*₽/день', price_text)
                if daily_price_match:
                    daily_price = daily_price_match.group(1).replace('\u00A0', '').replace(' ', '')

            # --- Извлекаем общую цену ---
            total_price_element = self.page.locator("div.block-info div.info-sum")
            total_price_text = await total_price_element.text_content()
            total_price_match = re.search(r'(\d+[\s\u00A0]*\d*)\s*₽', total_price_text)
            total_price = total_price_match.group(1).replace('\u00A0', '').replace(' ', '') if total_price_match else ""

            # --- Извлекаем количество блюд ---
            # Берем активную кнопку выбора блюд
            active_meals_button = self.page.locator(
                "div.meals-selector button.active")  # Замените селектор на актуальный!
            meals_count = ""
            if await active_meals_button.count() > 0:
                meals_text = await active_meals_button.text_content()
                meals_count_match = re.search(r'(\d+)\s+блюд', meals_text)
                if meals_count_match:
                    meals_count = meals_count_match.group(1)

            # --- Вычисляем цену за приём пищи ---
            price_per_meal = ""
            if daily_price and meals_count:
                try:
                    price_per_meal = str(round(int(daily_price) / int(meals_count)))
                except (ValueError, ZeroDivisionError):
                    price_per_meal = ""

            return {
                "Программа": program_name,
                "Калории": calories,
                "Количество дней": days_count,
                "Приёмов пищи в день": meals_count,
                "Цена за день (₽)": daily_price,
                "Общая цена (₽)": total_price,
                "Цена за приём (₽)": price_per_meal,
                "Код типа питания": nutrition_type,
                "Код приёмов": meals,
                "Код дней": days
            }

        except Exception as e:
            print(f"Ошибка при извлечении данных ({nutrition_type}, {meals}, {days}): {e}")
            return None

    async def prosto(self):
        await self.click(nutrition['prosto'])
        for meals_key, meals_locator in number_of_receptions_prosto.items():
            await self.click(meals_locator)
            for days_key, days_locator in number_of_days_prosto.items():
                await self.click(days_locator)
                info = await self.extract_order_info('prosto', meals_key, days_key)
                self.results.append(info)

    async def lite(self):
        await self.click(nutrition['lite'])
        # for meals_key, meals_locator in number_of_receptions_hit.items():
        #     await self.click(meals_locator)
        #     for days_key, days_locator in number_of_days.items():
        #         await self.click(days_locator)
        #         info = await self.extract_order_info('hit', meals_key, days_key)
        #         self.results.append(info)

    async def travel(self):
        await self.click(nutrition['travel'])
        # for meals_key, meals_locator in number_of_receptions_fit.items():
        #     await self.click(meals_locator)
        #     for days_key, days_locator in number_of_days.items():
        #         await self.click(days_locator)
        #         info = await self.extract_order_info('fit', meals_key, days_key)
        #         self.results.append(info)

    async def parser(self):
        await self.open_page()
        await self.prosto()

        await self.save_to_csv()

    async def save_to_csv(self):
        if not self.results:
            print("Нет данных для сохранения.")
            return

        # Добавляем дату к имени файла для удобного сравнения
        date_str = datetime.now().strftime("%Y-%m-%d_%H-%M")
        filename = f"m-food {date_str}.csv"

        with open(filename, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=self.results[0].keys())
            writer.writeheader()
            writer.writerows(self.results)
        print(f"Сохранено {len(self.results)} записей в {filename}")

    async def close(self):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()


async def main():
    lk = LevelKitchen()
    try:
        await lk.parser()
    finally:
        await lk.close()


if __name__ == "__main__":
    asyncio.run(main())
