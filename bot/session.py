"""Подключение к Chrome по CDP и работа с вкладкой hh.ru."""
import time

from playwright.sync_api import sync_playwright

CDP_URL = "http://localhost:29229"
HH_HOME = "https://hh.ru/applicant/resumes"


class HhSession:
    def __init__(self):
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.connect_over_cdp(CDP_URL)
        self.context = self.browser.contexts[0]
        self.page = self._get_hh_page()

    def _get_hh_page(self):
        for pg in self.context.pages:
            if "hh.ru" in pg.url:
                return pg
        page = self.context.new_page()
        page.goto(HH_HOME, wait_until="domcontentloaded")
        return page

    def is_logged_in(self):
        """Проверка по наличию ссылки выхода/профиля на странице резюме."""
        try:
            html = self.page.evaluate(
                """async () => {
                    const r = await fetch('/applicant/resumes', {headers: {'Accept': 'text/html'}});
                    return await r.text();
                }"""
            )
        except Exception:
            return False
        # залогиненный пользователь видит список резюме и ссылку на настройки
        return ('/resume/' in html) and ('applicant/resumes' in html) and ('Войти' not in html[:200000])

    def close(self):
        try:
            self._pw.stop()
        except Exception:
            pass
