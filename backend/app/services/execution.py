"""Browser-based test execution with outbound target validation."""

from __future__ import annotations

import ipaddress
import os
import socket
from time import perf_counter
from urllib.parse import urljoin, urlparse

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


def _private_targets_allowed() -> bool:
    """Private targets are opt-in for trusted local development environments."""
    return os.getenv("ALLOW_PRIVATE_TARGETS", "false").strip().lower() in {
        "1", "true", "yes", "on"
    }


def _validate_target(target_url: str) -> None:
    """Reject malformed URLs and destinations that resolve to non-public IPs.

    Set ALLOW_PRIVATE_TARGETS=true only when running in a trusted environment
    where localhost/private-network test targets are intentionally required.
    """
    try:
        parsed = urlparse(target_url)
        hostname = parsed.hostname
        # Accessing .port also validates malformed port values.
        parsed.port
    except ValueError as exc:
        raise ValueError("Target URL is malformed.") from exc

    if parsed.scheme not in {"http", "https"} or not hostname:
        raise ValueError("Only valid HTTP/HTTPS target URLs are allowed.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Target URLs must not contain embedded credentials.")

    if _private_targets_allowed():
        return

    try:
        literal_ip = ipaddress.ip_address(hostname)
        addresses = [literal_ip]
    except ValueError:
        try:
            resolved = socket.getaddrinfo(
                hostname,
                parsed.port or (443 if parsed.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
        except socket.gaierror as exc:
            raise ValueError("Target hostname could not be resolved.") from exc
        addresses = [ipaddress.ip_address(item[4][0]) for item in resolved]

    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("Targets resolving to private or non-public networks are blocked.")


def _guard_browser_request(route) -> None:
    """Apply the same destination policy to redirects and browser subrequests."""
    try:
        _validate_target(route.request.url)
    except ValueError:
        route.abort()
        return
    route.continue_()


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
            try:
                page = browser.new_page()
                page.route("**/*", _guard_browser_request)
                response = page.goto(
                    destination,
                    wait_until="domcontentloaded",
                    timeout=15000,
                )
                actual_status = response.status if response else None
                if actual_status == case.expected_status:
                    result_status = "passed"
                else:
                    error = f"Expected HTTP {case.expected_status}, received {actual_status}."
            finally:
                try:
                    browser.close()
                except Exception:
                    # Preserve the execution result; browser shutdown is best-effort.
                    pass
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
