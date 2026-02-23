"""
Task-end webhook (Feishu / Lark format), independent from onepush.
Sends a summary JSON POST when all scheduled tasks finish.
"""

from datetime import datetime

from module.logger import logger

_requests = None


def _get_requests():
    global _requests
    if _requests is None:
        import requests as r
        _requests = r
    return _requests


def _feishu_post(url: str, text: str) -> bool:
    """
    Send a Feishu text message to the given webhook URL.

    Returns:
        True if request succeeded (2xx), False otherwise.
    """
    payload = {
        "msg_type": "text",
        "content": {
            "text": text,
        },
    }
    try:
        requests = _get_requests()
        resp = requests.post(url, json=payload, timeout=10)
        if 200 <= resp.status_code < 300:
            logger.info("Task-end webhook sent successfully")
            return True
        logger.warning(f"Task-end webhook failed: HTTP {resp.status_code}")
        return False
    except Exception as e:
        logger.warning(f"Task-end webhook error: {e}")
        return False


def send_task_summary_webhook(url: str, config, config_name: str = "alas") -> bool:
    """
    Send a daily task summary to a Feishu webhook after all tasks complete.

    Reads stored game data (TrailblazePower, DailyActivity, Relic, Credit,
    StellarJade) from config and formats a human-readable summary.

    Args:
        url: Feishu webhook URL.
        config: AzurLaneConfig instance with stored data.
        config_name: Config instance name.

    Returns:
        True if request succeeded, False otherwise.
    """
    if not (url and url.strip()):
        return False
    url = url.strip()

    try:
        stored = config.stored
        power = stored.TrailblazePower.predict_current()
        power_total = stored.TrailblazePower.FIXED_TOTAL
        activity_val = stored.DailyActivity.value
        activity_total = stored.DailyActivity.FIXED_TOTAL
        relic_val = stored.Relic.value
        relic_total = stored.Relic.FIXED_TOTAL
        credit = stored.Credit.value
        jade = stored.StallerJade.value
    except Exception as e:
        logger.warning(f"Task-end webhook failed to read stored data: {e}")
        power = power_total = 0
        activity_val = activity_total = 0
        relic_val = relic_total = 0
        credit = jade = 0

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    text = (
        f"[StarRailCopilot] 今日任务完成总结\n"
        f"配置: {config_name}\n"
        f"─────────────\n"
        f"开拓力: {power}/{power_total}\n"
        f"活跃度: {activity_val}/{activity_total}\n"
        f"遗器数量: {relic_val}/{relic_total}\n"
        f"星琼: {jade}\n"
        f"信用点: {credit:,}\n"
        f"─────────────\n"
        f"时间: {timestamp}"
    )
    return _feishu_post(url, text)
