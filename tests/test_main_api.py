from karasolve.main import Api


def test_api_has_close_method():
    api = Api()
    assert callable(api.close)


def test_api_close_destroys_first_window(monkeypatch):
    import webview
    destroyed = []

    class FakeWindow:
        def destroy(self):
            destroyed.append(True)

    monkeypatch.setattr(webview, "windows", [FakeWindow()])
    Api().close()
    assert destroyed == [True]
