import httpx
import pytest
import respx

from bot.api import Api, ApiError, NotLinked

BASE = "http://api.test"


@pytest.fixture
def api():
    return Api(BASE, "secret")


@respx.mock
async def test_token_is_cached_and_bot_header_sent(api):
    token_route = respx.post(f"{BASE}/bot/token").mock(
        return_value=httpx.Response(200, json={"access_token": "jwt-1", "token_type": "bearer"})
    )
    me_route = respx.get(f"{BASE}/me").mock(return_value=httpx.Response(200, json={"name": "Папа"}))

    assert (await api.me(42))["name"] == "Папа"
    assert (await api.me(42))["name"] == "Папа"
    assert token_route.call_count == 1
    assert token_route.calls[0].request.headers["X-Bot-Token"] == "secret"
    assert me_route.calls[0].request.headers["Authorization"] == "Bearer jwt-1"


@respx.mock
async def test_not_linked(api):
    respx.post(f"{BASE}/bot/token").mock(return_value=httpx.Response(404, json={"detail": "x"}))
    with pytest.raises(NotLinked):
        await api.me(1)


@respx.mock
async def test_401_refreshes_token_once(api):
    respx.post(f"{BASE}/bot/token").mock(
        side_effect=[
            httpx.Response(200, json={"access_token": "old"}),
            httpx.Response(200, json={"access_token": "new"}),
        ]
    )
    respx.get(f"{BASE}/me").mock(
        side_effect=[httpx.Response(401, json={"detail": "expired"}), httpx.Response(200, json={})]
    )
    assert await api.me(1) == {}


@respx.mock
async def test_error_detail_is_passed_to_user(api):
    respx.post(f"{BASE}/bot/token").mock(
        return_value=httpx.Response(200, json={"access_token": "t"})
    )
    respx.post(f"{BASE}/days/today/segments").mock(
        return_value=httpx.Response(409, json={"detail": "В сутках только 1440 минут"})
    )
    with pytest.raises(ApiError) as exc:
        await api.add_segment(1, role_id=1, minutes=100)
    assert exc.value.status == 409
    assert "1440" in exc.value.detail


@respx.mock
async def test_network_error(api):
    respx.post(f"{BASE}/bot/link").mock(side_effect=httpx.ConnectError("boom"))
    with pytest.raises(ApiError) as exc:
        await api.link(1, "123456", "en")
    assert exc.value.status == 0


@respx.mock
async def test_language_follows_the_account_and_is_cached(api):
    respx.post(f"{BASE}/bot/token").mock(
        return_value=httpx.Response(200, json={"access_token": "t"})
    )
    me = respx.get(f"{BASE}/me").mock(return_value=httpx.Response(200, json={"language": "it"}))
    assert await api.language(1, "ru") == "it"
    assert await api.language(1, "ru") == "it"
    assert me.call_count == 1

    respx.patch(f"{BASE}/me").mock(return_value=httpx.Response(200, json={"language": "en"}))
    await api.set_language(1, "en")
    assert await api.language(1, "ru") == "en"

    # срок вышел, а API молчит: остаёмся на последнем известном
    api._languages[1] = ("en", 0.0)
    me.mock(side_effect=httpx.ConnectError("boom"))
    assert await api.language(1, "ru") == "en"


@respx.mock
async def test_unlinked_person_gets_telegram_language(api):
    respx.post(f"{BASE}/bot/token").mock(return_value=httpx.Response(404, json={"detail": "x"}))
    assert await api.language(1, "it-IT") == "it"
    assert await api.language(1, "de") == "en"
    route = respx.post(f"{BASE}/bot/link").mock(
        return_value=httpx.Response(200, json={"name": "Alex", "language": "ru"})
    )
    await api.link(1, "123456", "it")
    assert route.calls[0].request.headers["Accept-Language"] == "it"
    assert await api.language(1, "it") == "ru"
