"""Talk to a running Steam through its local debugging port (the one Decky uses).

Steam only opens the port if ~/.local/share/Steam/.cef-enable-remote-debugging exists.
The interface is undocumented, so every failure raises Unavailable and callers fall back.
"""
import json
import time
import urllib.request

from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtWebSockets import QWebSocket

PORT = 8080
TIMEOUT = 5  # seconds


class Unavailable(Exception):
    pass


def _socket_url():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{PORT}/json", timeout=2) as reply:
            targets = json.load(reply)
        for target in targets:
            # Port 8080 is popular: make sure this really is Steam.
            if (target["title"] == "SharedJSContext"
                    and target["url"].startswith("https://steamloopback.host/")):
                return f"ws://127.0.0.1:{PORT}/devtools/page/{target['id']}"
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Unavailable(f"Steam's debugging port did not answer: {e}") from e
    raise Unavailable("Steam's debugging port is not ready.")


def _evaluate(expression):
    """Run JavaScript in Steam's UI and return its (awaited) result."""
    request = json.dumps({"id": 1, "method": "Runtime.evaluate", "params": {
        "expression": expression, "awaitPromise": True, "returnByValue": True}})
    replies = []
    loop = QEventLoop()
    socket = QWebSocket()

    def received(message):
        reply = json.loads(message)
        if reply.get("id") == 1:
            replies.append(reply)
            loop.quit()

    socket.connected.connect(lambda: socket.sendTextMessage(request))
    socket.textMessageReceived.connect(received)
    socket.disconnected.connect(loop.quit)
    socket.errorOccurred.connect(lambda _: loop.quit())
    timer = QTimer(singleShot=True)
    timer.timeout.connect(loop.quit)
    timer.start(TIMEOUT * 1000)
    socket.open(QUrl(_socket_url()))
    loop.exec(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
    timer.stop()
    socket.abort()

    if not replies:
        raise Unavailable("Steam did not answer.")
    result = replies[0].get("result", {})
    if "error" in replies[0] or "exceptionDetails" in result:
        raise Unavailable("Steam rejected the request.")
    return result.get("result", {}).get("value")


def get_options(appid):
    value = _evaluate("""new Promise((resolve, reject) => {
        let handle;
        const done = (settle, value) => {
            clearTimeout(timer);
            setTimeout(() => handle?.unregister());
            settle(value);
        };
        const timer = setTimeout(() => done(reject, "timeout"), 3000);
        handle = SteamClient.Apps.RegisterForAppDetails(%d,
            details => done(resolve, details.strLaunchOptions));
    })""" % int(appid))
    if not isinstance(value, str):
        raise Unavailable("Steam did not return the launch options.")
    return value


def set_options(appid, options):
    """Set launch options and confirm that Steam has taken them."""
    _evaluate(f"void SteamClient.Apps.SetAppLaunchOptions({int(appid)}, {json.dumps(options)})")
    for _ in range(5):
        if get_options(appid) == options:
            return
        time.sleep(0.2)
    raise Unavailable("Steam did not keep the new launch options.")
