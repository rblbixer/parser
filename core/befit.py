import asyncio
import csv
import re
from datetime import datetime
from playwright.async_api import async_playwright

nutrition = {
    'fit': '//div[@title="Классическое правильное питание"]',
    'hit': '//div[@title="Просто вкусное меню по калориям"]',
    'pro': '//div[@title="Меню с повышенным содержанием белка и клетчатки"]'
}

number_of_receptions_fit = {
    '3_meals': "text='3 приема'",
    '4_meals': "text='4 приема'",
    '5_meals_1500': "text='1500'",
    '5_meals_2000': "text='2000'",
    '6_meals': "text='6 приемов'",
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

number_of_days_pro = {
    '2_day': "div.two_day_program .main",
    '5_day': "div.five_day_program .main",
    '6_day': "div.six_day_program .main",
    '12_day': "div.twelve_day_program .main"
}


class LevelKitchen:
    def __init__(self):
        self.url = "https://spb.letbefit.ru/"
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
            # Извлекаем информацию о программе
            program_info = (await self.page.locator("span.order-info__program").text_content()).strip()

            # Парсим программу для извлечения типа, калорий и дней
            program_parts = program_info.split(',')
            program_name = program_parts[0].strip() if len(program_parts) > 0 else ""
            calories = program_parts[1].strip() if len(program_parts) > 1 else ""
            days_text = program_parts[2].strip() if len(program_parts) > 2 else ""

            # Извлекаем цену за день
            daily_price_element = self.page.locator("div.option-data__text_main.ruble-regular").filter(
                has_text=re.compile(r"блюд[а]?\s+в\s+день\s+за")
            )
            daily_price_text = await daily_price_element.text_content()

            # Извлекаем количество блюд и цену за день из текста
            meals_count_match = re.search(r'(\d+)\s+блюд[а]?', daily_price_text)
            meals_count = meals_count_match.group(1) if meals_count_match else ""

            daily_price_match = re.search(r'(\d+[\s\u00A0]*\d*)\s*₽', daily_price_text)
            daily_price = daily_price_match.group(1).replace('\u00A0', '').replace(' ', '') if daily_price_match else ""

            # Извлекаем общую цену
            order_price_text = (await self.page.locator("div.fond-mobile").inner_text()).strip()
            total_price_match = re.search(r'(\d+[\s\u00A0]*\d*)\s*₽', order_price_text)
            total_price = total_price_match.group(1).replace('\u00A0', '').replace(' ', '') if total_price_match else ""

            # Извлекаем количество дней из дней текста
            days_count_match = re.search(r'(\d+)', days_text)
            days_count = days_count_match.group(1) if days_count_match else ""

            return {
                "Программа": program_name,
                "Калории": calories,
                "Количество дней": days_count,
                "Приёмов пищи в день": meals_count,
                "Цена за день (₽)": daily_price,
                "Общая цена (₽)": total_price,
                "Цена за приём (₽)": str(
                    round(int(daily_price) / int(meals_count))) if daily_price and meals_count else "",
                "Код типа питания": nutrition_type,
                "Код приёмов": meals,
                "Код дней": days
            }
        except Exception as e:
            print(f"Ошибка при извлечении данных ({nutrition_type}, {meals}, {days}): {e}")
            return None

    async def pro(self):
        await self.click(nutrition['pro'])
        for meals_key, meals_locator in number_of_receptions_pro.items():
            await self.click(meals_locator)
            for days_key, days_locator in number_of_days_pro.items():
                await self.click(days_locator)
                info = await self.extract_order_info('pro', meals_key, days_key)
                self.results.append(info)

    async def hit(self):
        await self.click(nutrition['hit'])
        for meals_key, meals_locator in number_of_receptions_hit.items():
            await self.click(meals_locator)
            for days_key, days_locator in number_of_days.items():
                await self.click(days_locator)
                info = await self.extract_order_info('hit', meals_key, days_key)
                self.results.append(info)

    async def fit(self):
        await self.click(nutrition['fit'])
        for meals_key, meals_locator in number_of_receptions_fit.items():
            await self.click(meals_locator)
            for days_key, days_locator in number_of_days.items():
                await self.click(days_locator)
                info = await self.extract_order_info('fit', meals_key, days_key)
                self.results.append(info)

    async def parser(self):
        await self.open_page()
        await self.fit()
        await self.hit()
        await self.pro()
        await self.save_to_csv()

    async def save_to_csv(self):
        if not self.results:
            print("Нет данных для сохранения.")
            return

        # Добавляем дату к имени файла для удобного сравнения
        date_str = datetime.now().strftime("%Y-%m-%d_%H-%M")
        filename = f"levelkitchen_orders_{date_str}.csv"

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
