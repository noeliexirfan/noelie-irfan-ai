"""
Parses the User-Agent header into device type and browser name using the
`user-agents` library. This is real, verifiable data (it's in every request),
unlike geolocation or traffic-source attribution which would require a
third-party service or ad/referrer tracking we don't have — those are
intentionally NOT faked elsewhere in this app.
"""

from user_agents import parse as parse_ua


def parse_request_ua(user_agent_string):
    if not user_agent_string:
        return {"device_type": "unknown", "browser": "unknown"}
    try:
        ua = parse_ua(user_agent_string)
    except Exception:
        return {"device_type": "unknown", "browser": "unknown"}

    if ua.is_bot:
        device_type = "bot"
    elif ua.is_mobile:
        device_type = "mobile"
    elif ua.is_tablet:
        device_type = "tablet"
    elif ua.is_pc:
        device_type = "pc"
    else:
        device_type = "other"

    browser = ua.browser.family or "unknown"
    return {"device_type": device_type, "browser": browser}
