import io
import json

from rastro_ia import azure


def test_lista_repositorios_ignora_desativados(monkeypatch):
    payload = {"value": [
        {"name": "web", "remoteUrl": "https://org@dev.azure.com/org/proj/_git/web",
         "webUrl": "https://dev.azure.com/org/proj/_git/web"},
        {"name": "api", "remoteUrl": "https://dev.azure.com/org/proj/_git/api", "isDisabled": True},
    ]}
    seen = {}

    def fake_urlopen(request, timeout):
        seen["url"] = request.full_url
        seen["auth"] = request.get_header("Authorization")
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(azure.urllib.request, "urlopen", fake_urlopen)
    client = azure.AzureDevOps("org", "proj", "segredo")
    repos = client.repositories()

    assert seen["url"].startswith("https://dev.azure.com/org/proj/_apis/git/repositories")
    assert seen["auth"].startswith("Basic ")
    assert [r.name for r in repos] == ["api", "web"]
    assert repos[0].disabled is True


def test_remove_usuario_da_url_de_clone():
    assert azure._without_user("https://org@dev.azure.com/org/proj/_git/web") == "https://dev.azure.com/org/proj/_git/web"
