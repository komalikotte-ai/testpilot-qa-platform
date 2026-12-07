from time import perf_counter
from urllib.parse import urljoin, urlparse
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


def _validate_target(target_url: str) -> None:
    parsed = urlparse(target_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only valid HTTP/HTTPS target URLs are allowed.")
    # Avoid localhost/private-network protections being mistaken for a security boundary:
    # this MVP is intended for trusted local/dev environments and authorized targets only.


def execute_case(case, target_url: str) -> dict:
    _validate_target(target_url)
    destination = urljoin(target_url.rstrip("/") + "/", case.target_path.lstrip("/"))
    started = perf_counter()
    actual_status = None
    error = ""
    result_status = "failed"

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page()
            response = page.goto(destination, wait_until="domcontentloaded", timeout=15000)
            actual_status = response.status if response else None
            if actual_status == case.expected_status:
                result_status = "passed"
            else:
                error = f"Expected HTTP {case.expected_status}, received {actual_status}."
            browser.close()
    except PlaywrightTimeoutError:
        error = "Navigation timed out after 15 seconds."
    except Exception as exc:
        error = f"{type(exc).__name__}: {str(exc)[:500]}"

    duration_ms = int((perf_counter() - started) * 1000)
    return {
        "case_id": case.id,
        "case_name": case.name,
        "status": result_status,
        "actual_status": actual_status,
        "expected_status": case.expected_status,
        "duration_ms": duration_ms,
        "error_message": error,
    }
