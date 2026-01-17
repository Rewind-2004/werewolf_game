from playwright.sync_api import sync_playwright

def verify_frontend():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        # Go to app
        page.goto("http://localhost:8000")

        # Click Start New Game
        page.click("text=New Game")

        # Wait for seat updates
        page.wait_for_selector(".seat.user")

        # Take screenshot of lobby/board
        page.screenshot(path="verification/game_board.png")

        # Click Next Step a few times to see Night phase
        page.click("text=Next Step")
        page.wait_for_timeout(1000)

        # Take screenshot of Night
        page.screenshot(path="verification/night_phase.png")

        browser.close()

if __name__ == "__main__":
    verify_frontend()
