from unittest.mock import patch, MagicMock, PropertyMock

import pytest

from module.notify.webhook import _feishu_post, send_task_summary_webhook


class TestFeishuPost:
    """Test low-level Feishu POST helper."""

    @patch("module.notify.webhook._get_requests")
    def test_success(self, mock_get_requests):
        mock_requests = MagicMock()
        mock_requests.post.return_value = MagicMock(status_code=200)
        mock_get_requests.return_value = mock_requests

        assert _feishu_post("https://example.com/hook", "hello") is True

        _, kwargs = mock_requests.post.call_args
        payload = kwargs["json"]
        assert payload["msg_type"] == "text"
        assert payload["content"]["text"] == "hello"

    @patch("module.notify.webhook._get_requests")
    def test_non_2xx(self, mock_get_requests):
        mock_requests = MagicMock()
        mock_requests.post.return_value = MagicMock(status_code=400)
        mock_get_requests.return_value = mock_requests

        assert _feishu_post("https://example.com/hook", "hello") is False

    @patch("module.notify.webhook._get_requests")
    def test_network_error(self, mock_get_requests):
        mock_requests = MagicMock()
        mock_requests.post.side_effect = ConnectionError("refused")
        mock_get_requests.return_value = mock_requests

        assert _feishu_post("https://example.com/hook", "hello") is False


def _make_mock_config(power=120, activity=500, relic=2236, credit=100000000, jade=53000):
    """Build a mock config object with stored data."""
    config = MagicMock()

    tp = MagicMock()
    tp.predict_current.return_value = power
    tp.FIXED_TOTAL = 300

    da = MagicMock()
    da.value = activity
    da.FIXED_TOTAL = 500

    rl = MagicMock()
    rl.value = relic
    rl.FIXED_TOTAL = 3000

    cr = MagicMock()
    cr.value = credit

    jd = MagicMock()
    jd.value = jade

    stored = MagicMock()
    stored.TrailblazePower = tp
    stored.DailyActivity = da
    stored.Relic = rl
    stored.Credit = cr
    stored.StallerJade = jd

    config.stored = stored
    return config


class TestSendTaskSummaryWebhook:
    """Test the summary webhook."""

    @pytest.mark.parametrize("url", [None, "", "   "])
    def test_empty_url_returns_false(self, url):
        config = _make_mock_config()
        assert send_task_summary_webhook(url=url, config=config) is False

    @patch("module.notify.webhook._feishu_post")
    def test_text_contains_all_fields(self, mock_post):
        mock_post.return_value = True
        config = _make_mock_config(power=120, activity=500, relic=2236, credit=101129031, jade=53143)

        result = send_task_summary_webhook(
            url="https://example.com/hook",
            config=config,
            config_name="src",
        )

        assert result is True
        mock_post.assert_called_once()
        url_arg, text_arg = mock_post.call_args[0]
        assert url_arg == "https://example.com/hook"
        assert "今日任务完成总结" in text_arg
        assert "src" in text_arg
        assert "120/300" in text_arg
        assert "500/500" in text_arg
        assert "2236/3000" in text_arg
        assert "53,143" not in text_arg  # jade is not formatted with comma
        assert "53143" in text_arg
        assert "101,129,031" in text_arg  # credit is formatted with comma

    @patch("module.notify.webhook._feishu_post")
    def test_url_stripped(self, mock_post):
        mock_post.return_value = True
        config = _make_mock_config()

        send_task_summary_webhook(url="  https://example.com/hook  ", config=config)

        url_arg, _ = mock_post.call_args[0]
        assert url_arg == "https://example.com/hook"

    @patch("module.notify.webhook._feishu_post")
    def test_stored_read_error_falls_back(self, mock_post):
        """If stored data cannot be read, send with zeros instead of crashing."""
        mock_post.return_value = True
        config = MagicMock()
        type(config).stored = PropertyMock(side_effect=Exception("no data"))

        result = send_task_summary_webhook(url="https://example.com/hook", config=config)

        assert result is True
        _, text_arg = mock_post.call_args[0]
        assert "0/0" in text_arg
