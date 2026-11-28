import asyncio
from playwright.async_api import async_playwright, Page
import logging
from num2words import num2words  # pyright: ignore[reportMissingTypeStubs, reportUnknownVariableType]

logger = logging.getLogger(__name__)

NO_PASSWORD_ERRORS = ["Please enter your password", "Voer uw wachtwoord in"]
WRONG_PASSWORD_ERRORS = ["Uw account of wachtwoord is onjuist", "Your account or password is incorrect"]


class UnknownError(Exception):
    """Raise when you have no idea what happend"""
    pass


class IncorrectUsername(Exception):
    """Raise when username is not correct"""
    pass


class IncorrectPassword(Exception):
    """Raise when code has retried the max amount of times"""
    pass


class FetchingError(Exception):
    """Raise when program is unable to fetch a header from a request"""
    pass


async def fill_username(page: Page, username: str, timeout: int = 30):
    await page.locator("#username").fill(username)
    await page.locator("#username_submit").click()
    logger.info("Submitted username")

    username_error = page.locator("#sl-form-field-error-1")

    # Wait until either the error shows or the page redirects to kmsi prompt
    await page.wait_for_load_state("load")

    # Check for both a password error and the kmsi (keep me signed in) prompt
    checks = [
        asyncio.create_task(page.wait_for_url("https://login.microsoftonline.com/**", timeout=0)),
        asyncio.create_task(username_error.wait_for(state='visible', timeout=0))
    ]

    finished, pending = await asyncio.wait(checks, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)

    # Stop checking for the last element
    for task in pending:
        task.cancel()

    # Check which element was found on the page
    if finished:
        # The task that finished first is the element that was found
        finished_task = finished.pop()
        redirected_to_microsoft = finished_task == checks[0]
        username_error_visible = finished_task == checks[1]
        if redirected_to_microsoft:
            logging.debug("Redirected to Microsoft login portal")
            return True
        elif username_error_visible:
            logger.warning("Username is incorrect")
            raise IncorrectUsername("Username is not correct")
        else:
            raise TimeoutError(f"Timeout of {timeout} seconds exceeded")


async def fill_password(page: Page, password: str, retries: int = 3, timeout: int = 30):
    """Fill in password and check if it is correct. Returns True if password is correct, False otherwise. Automatically retries three times if password is incorrect."""
    # Definition of all relevant page elements
    password_field = page.locator("[name='passwd']")
    kmsi_checkbox = page.locator("#KmsiCheckboxField")
    password_error = page.locator("#passwordError")
    submit_button = page.locator("#idSIButton9")

    # Wait until password is visible and page is done loading
    # If you don't wait for networkidle, the password is often not (fully) filled in
    await password_field.wait_for(state='visible')
    await page.wait_for_load_state("networkidle")

    for i in range(1, retries + 1):
        # Start with cleared password field
        await password_field.clear()

        # Fill in password and continue
        await password_field.fill(password)
        await submit_button.click()
        logger.debug("Submitted password")

        # Wait until either the error shows or the page redirects to kmsi prompt
        await page.wait_for_load_state("load")

        # Check for both a password error and the kmsi (keep me signed in) prompt
        checks = [
            asyncio.create_task(kmsi_checkbox.wait_for(state='visible', timeout=0)),
            asyncio.create_task(password_error.wait_for(state='visible', timeout=0))
        ]

        finished, pending = await asyncio.wait(checks, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)

        # Stop checking for the last element
        for task in pending:
            task.cancel()

        # Check which element was found on the page
        if finished:
            # The task that finished first is the element that was found
            finished_task = finished.pop()
            is_on_kmsi_page = finished_task == checks[0]
            password_error_visible = finished_task == checks[1]

            # Password is correct
            if is_on_kmsi_page:
                logger.debug("Password is correct")
                return True

            # Password is incorrect
            elif password_error_visible:
                # Get error text from page
                error_text: str = await password_error.inner_text()
                try_str: str = num2words(i, to="ordinal").capitalize()

                log_type = logger.warning if i == retries else logger.debug

                # Log type of error
                if any(keyword in error_text for keyword in NO_PASSWORD_ERRORS):
                    log_type(f"{try_str} try has failed; no password was entered")
                elif any(keyword in error_text for keyword in WRONG_PASSWORD_ERRORS):
                    log_type(f"{try_str} try has failed; password is wrong or wasn't entered correctly")
                else:
                    log_type(f"Unknown error occured when filling in password: {error_text}")
        else:
            raise TimeoutError(f"Timeout after {timeout} seconds while checking for kmsi prompt or password error")
    raise IncorrectPassword(f"Retried filling password {retries} times")


async def fetch_magister_token(base_url: str, username: str, password: str, headless: bool = True) -> tuple[str, int]:
    """Login to Magister and fetch user token and user id. Returns a tuple of (user_token, user_id)"""
    async with async_playwright() as playwright:
        # Start browser
        logging.info("Starting Playwright...")
        browser = await playwright.chromium.launch(headless=headless)
        page = await browser.new_page()

        # Go to Magister login page
        logging.info("Going to Magister Login page")
        await page.goto(f"https://{base_url}/oidc/redirect_callback.html")

        # Fill in credentials
        await fill_username(page, username)

        if not await fill_password(page, password):
            raise ValueError("Unable to fill password")

        # Click "Yes" on keep-me-signed-in prompt
        await page.locator("#idSIButton9").click()

        # Wait until student request is found
        async with page.expect_response("**.magister.net/api/account*", timeout=30_000) as response_info:
            response = await response_info.value
            body = await response.json()
            headers = await response.request.all_headers()

        logger.debug("Student request found")
        user_token = headers.get("authorization", None)
        student_info = body.get("Persoon", None)
        if student_info:
            user_id = student_info.get("Id", None)
        else:
            user_id = None

        if not user_token or not user_id:
            raise FetchingError(f"Unable to fetch {'token' if not user_token else 'user id'}")

        return user_token, user_id
