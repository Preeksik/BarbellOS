"""Miesięczne limity AI według planu konta (etap 8, krok 4): `core/ai_limits.py` i API."""

import asyncio
import datetime as dt
import uuid
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select

from app.ai.provider import ProviderUnavailable
from app.ai.router import AllProvidersFailed, Task
from app.api.deps import get_fdc_client
from app.core import ai_limits as limits
from app.db.models import AiRun, AppUser, Food, MealEntry, utcnow
from app.services import generic_search
from app.services.ai_calls import BUSY_MESSAGE, AiLimitExceeded, ai_slot, run_logged
from tests.test_ai_meals import estimate, item
from tests.test_coach import GOOD, log_food
from tests.test_generic_search import PEPPER, PEPPER_BOILED, GenericFdc
from tests.test_label import JPEG
from tests.test_plan_builder_ai import ANSWERS, BLUEPRINT, blueprint
from tests.test_plan_builder_manual import REVIEW, manual_preview, review

WARSAW = ZoneInfo("Europe/Warsaw")
OWNER, FRIEND = 1, 2
TODAY = dt.date(2026, 10, 28)
IMAGE = {"content": JPEG, "headers": {"Content-Type": "image/jpeg"}}
WEEK = f"/api/coach/week/{TODAY}"
SOUP = estimate(item("zupa", grams=300))

# ====================================================================== core/ai_limits.py


def test_every_task_has_a_bucket():
    """Nowe zadanie bez grupy byłoby wywołaniem bez limitu."""
    assert {task.value for task in Task} == set(limits.BUCKET_OF_TASK)
    assert {bucket: set(limits.tasks_of(bucket)) for bucket in limits.BUCKET_LABELS} == {
        "diet": {"meal_photo", "text_to_items", "label_to_food", "supplement_label"},
        "coach": {"day_summary", "week_review"},
        "plan": {"plan_build", "plan_review"},
        "helper": {"food_query", "generic_names"},
    }
    assert limits.bucket_of(Task.MEAL_PHOTO) == "diet"
    with pytest.raises(KeyError):
        limits.bucket_of("nowe_zadanie")


def test_limits_per_tier():
    assert limits.LIMITS == {
        "free": {"diet": 10, "coach": 2, "plan": 0, "helper": 60},
        "pro": {"diet": 300, "coach": 100, "plan": 30, "helper": 500},
    }


@pytest.mark.parametrize("tier", ["free", "pro"])
@pytest.mark.parametrize("bucket", ["diet", "coach", "plan", "helper"])
def test_bucket_boundaries(tier, bucket):
    limit = limits.LIMITS[tier][bucket]
    full = limits.bucket_status(tier, bucket, limit)
    assert (full.used, full.limit, full.remaining, full.allowed) == (limit, limit, 0, False)
    over = limits.bucket_status(tier, bucket, limit + 5)  # np. po zmianie planu z Pro na Free
    assert (over.remaining, over.allowed) == (0, False)
    if limit:
        last = limits.bucket_status(tier, bucket, limit - 1)
        assert (last.remaining, last.allowed) == (1, True)
        assert limits.bucket_status(tier, bucket, 0).remaining == limit


@pytest.mark.parametrize("tier", ["", None, "Pro", "enterprise"])
def test_unknown_tier_means_free(tier):
    assert limits.normalize_tier(tier) == "free"
    assert limits.bucket_status(tier, "plan", 0).allowed is False


def test_visible_limits_skip_helper_and_retired_tasks():
    ok = ["meal_photo", "text_to_items", "day_summary", "food_query", "food_query", "wycofane"]
    shown = limits.visible_limits("free", ok)
    assert [(b.key, b.label, b.used, b.limit, b.remaining) for b in shown] == [
        ("diet", "Posiłki i etykiety", 2, 10, 8),
        ("coach", "Coach", 1, 2, 1),
        ("plan", "Plan treningowy AI", 0, 0, 0),
    ]


def test_denial_messages():
    plan = limits.bucket_status("free", "plan", 0)
    assert limits.denial_message("free", plan) == (
        "Kreator i ocena planu przez AI są dostępne w planie Pro."
    )
    diet = limits.bucket_status("free", "diet", 10)
    assert limits.denial_message("free", diet) == (
        "Wykorzystałeś miesięczny limit w grupie Posiłki i etykiety (10/10) w planie Free. "
        "Nowy limit od 1. dnia kolejnego miesiąca."
    )
    coach = limits.bucket_status("pro", "coach", 100)
    assert "Coach (100/100) w planie Pro" in limits.denial_message("pro", coach)
    other = limits.BucketStatus(key="coach", label="Coach", used=0, limit=0)
    assert limits.denial_message("free", other) == "Coach: funkcja dostępna w planie Pro."


def test_month_is_calendar_month_in_user_zone():
    start, end = limits.month_bounds(2026, 12, WARSAW)
    assert start == dt.datetime(2026, 11, 30, 23, tzinfo=dt.UTC)
    assert end == dt.datetime(2026, 12, 31, 23, tzinfo=dt.UTC)
    # 23:30 UTC 31 grudnia to w Polsce już styczeń: nowy miesiąc, nowy limit.
    late = dt.datetime(2026, 12, 31, 23, 30, tzinfo=dt.UTC)
    assert limits.current_month(late, WARSAW) == limits.month_bounds(2027, 1, WARSAW)
    before = dt.datetime(2026, 12, 31, 22, 59, tzinfo=dt.UTC)
    assert limits.current_month(before, WARSAW) == (start, end)
    # Lato i zima w jednym miesiącu (zmiana czasu 29.03.2026).
    start, end = limits.month_bounds(2026, 3, WARSAW)
    assert (start.utcoffset(), end.utcoffset()) == (dt.timedelta(hours=1), dt.timedelta(hours=2))


# ====================================================================== API


def spend(db_factory, user_id: int, task: str, n: int, *, status="ok", at=None) -> None:
    with db_factory() as db:
        db.add_all(
            AiRun(
                user_id=user_id,
                task=task,
                provider="gemini",
                model="gemini-test",
                status=status,
                created_at=at or utcnow(),
            )
            for _ in range(n)
        )
        db.commit()


def count_runs(db_factory, user_id: int) -> int:
    with db_factory() as db:
        query = select(func.count()).select_from(AiRun).where(AiRun.user_id == user_id)
        return db.scalar(query)


def shown(client) -> dict:
    body = client.get("/api/ai/usage").json()
    return {b["key"]: (b["used"], b["limit"], b["remaining"]) for b in body["limits"]}


def soup(client):
    return client.post("/api/ai/meal/text", json={"text": "zupa"})


def test_free_account_cannot_use_plan_ai(owner, friend, label_ai, db_factory):
    build = friend.post("/api/training/builder/ai/preview", json=ANSWERS)
    plan = manual_preview(friend).json()["plan"]  # plan własny działa bez AI
    for response in (build, review(friend, plan)):
        assert response.status_code == 403
        assert response.json() == {
            "detail": "Kreator i ocena planu przez AI są dostępne w planie Pro."
        }
    assert label_ai.calls == []  # dostawca nie dostał ani jednego zapytania
    assert count_runs(db_factory, FRIEND) == 0

    label_ai.outcomes = [BLUEPRINT, REVIEW]
    assert owner.post("/api/training/builder/ai/preview", json=ANSWERS).status_code == 200
    assert review(owner, plan).status_code == 200


def test_every_diet_endpoint_shares_ten_calls(owner, friend, label_ai, db_factory):
    label_ai.outcomes = [SOUP] * 10
    for _ in range(10):
        assert soup(friend).status_code == 200
    assert shown(friend)["diet"] == (10, 10, 0)
    calls = len(label_ai.calls)
    for denied in (
        soup(friend),
        friend.post("/api/ai/meal/photo", **IMAGE),
        friend.post("/api/foods/label", **IMAGE),
        friend.post("/api/ai/supplement/label", **IMAGE),
    ):
        assert denied.status_code == 429
        assert denied.json()["detail"] == (
            "Wykorzystałeś miesięczny limit w grupie Posiłki i etykiety (10/10) w planie Free. "
            "Nowy limit od 1. dnia kolejnego miesiąca."
        )
    assert len(label_ai.calls) == calls
    assert count_runs(db_factory, FRIEND) == 10  # odmowa nie zostawia śladu w liczniku

    # Limit jednego konta nie dotyczy drugiego.
    label_ai.outcomes = [SOUP]
    assert soup(owner).status_code == 200


def test_usage_of_another_account_does_not_count(owner, friend, label_ai, db_factory):
    spend(db_factory, OWNER, "meal_photo", 50)
    label_ai.outcomes = [SOUP]
    assert soup(friend).status_code == 200


def test_coach_after_two_comments(owner, friend, label_ai, db_factory):
    log_food(friend, TODAY)
    day = WEEK.replace("week", "day")
    label_ai.outcomes = [GOOD, GOOD]
    assert friend.post(WEEK).status_code == 200
    assert friend.post(day).status_code == 200
    for url in (WEEK, day):
        denied = friend.post(url)
        assert denied.status_code == 429
        assert "w grupie Coach (2/2) w planie Free" in denied.json()["detail"]
    assert len(label_ai.calls) == 2
    # Zapisany komentarz i fakty są dalej dostępne.
    assert friend.get(WEEK).json()["note"]["headline"] == GOOD["headline"]
    assert shown(friend) == {"diet": (0, 10, 10), "coach": (2, 2, 0), "plan": (0, 0, 0)}


def test_failed_calls_do_not_use_the_limit(owner, friend, label_ai, db_factory):
    spend(db_factory, FRIEND, "meal_photo", 9)
    spend(db_factory, FRIEND, "meal_photo", 5, status="error")
    label_ai.outcomes = [ProviderUnavailable("awaria")] * 2
    assert soup(friend).status_code == 502
    assert count_runs(db_factory, FRIEND) == 16  # nieudane próby zostają w liczniku kosztów
    label_ai.outcomes = [SOUP]
    assert soup(friend).status_code == 200
    assert soup(friend).status_code == 429

    # Komentarz Coacha z liczbą spoza faktów jest odrzucany: dwie próby, zero z limitu.
    log_food(friend, TODAY)
    label_ai.outcomes = [{**GOOD, "headline": "Zjadłeś 98765 kcal."}] * 2
    assert friend.post(WEEK).status_code == 502
    assert shown(friend)["coach"] == (0, 2, 2)


def test_rejected_plan_does_not_use_the_limit(owner, label_ai, db_factory):
    """Szkic planu odrzucony przez kod kończy się 502: użytkownik nic nie dostał."""
    label_ai.outcomes = [blueprint(days=BLUEPRINT["days"][:2])]
    assert owner.post("/api/training/builder/ai/preview", json=ANSWERS).status_code == 502
    assert shown(owner)["plan"] == (0, 30, 30)
    by_task = owner.get("/api/ai/usage").json()["by_task"]
    assert [(t["task"], t["runs"], t["failed"]) for t in by_task] == [("plan_build", 1, 1)]


def test_previous_month_does_not_count(owner, friend, label_ai, db_factory):
    start, _ = limits.current_month(utcnow(), WARSAW)
    spend(db_factory, FRIEND, "text_to_items", 10, at=start - dt.timedelta(seconds=1))
    spend(db_factory, FRIEND, "text_to_items", 9, at=start)
    assert shown(friend)["diet"] == (9, 10, 1)
    label_ai.outcomes = [SOUP]
    assert soup(friend).status_code == 200
    assert soup(friend).status_code == 429
    previous = (start - dt.timedelta(days=1)).strftime("%Y-%m")
    past = friend.get("/api/ai/usage", params={"month": previous}).json()
    assert [b["used"] for b in past["limits"]] == [10, 0, 0]


def test_pro_account_has_higher_limits(owner, label_ai, db_factory):
    spend(db_factory, OWNER, "meal_photo", 299)
    label_ai.outcomes = [SOUP]
    assert soup(owner).status_code == 200
    denied = soup(owner)
    assert denied.status_code == 429
    assert "(300/300) w planie Pro" in denied.json()["detail"]
    spend(db_factory, OWNER, "plan_build", 30)
    denied = owner.post("/api/training/builder/ai/preview", json=ANSWERS)
    assert denied.status_code == 429 and "(30/30)" in denied.json()["detail"]


def test_limit_follows_the_tier(owner, friend, label_ai, db_factory):
    spend(db_factory, FRIEND, "meal_photo", 10)
    assert soup(friend).status_code == 429
    with db_factory() as db:
        db.get(AppUser, FRIEND).tier = "pro"
        db.commit()
    label_ai.outcomes = [SOUP]
    assert soup(friend).status_code == 200


def test_usage_shows_tier_and_limits_of_both_accounts(owner, friend, db_factory):
    spend(db_factory, OWNER, "plan_review", 3)
    spend(db_factory, FRIEND, "label_to_food", 4)
    spend(db_factory, FRIEND, "food_query", 7)
    mine, theirs = (c.get("/api/ai/usage").json() for c in (owner, friend))
    assert (mine["tier"], theirs["tier"]) == ("pro", "free")
    assert mine["limits"] == [
        {"key": "diet", "label": "Posiłki i etykiety", "used": 0, "limit": 300, "remaining": 300},
        {"key": "coach", "label": "Coach", "used": 0, "limit": 100, "remaining": 100},
        {"key": "plan", "label": "Plan treningowy AI", "used": 3, "limit": 30, "remaining": 27},
    ]
    assert shown(friend) == {"diet": (4, 10, 6), "coach": (0, 2, 2), "plan": (0, 0, 0)}


# ====================================================================== tłumaczenia (helper)


@pytest.fixture
def usda(owner):
    generic_search.clear_cache()
    owner.app.dependency_overrides[get_fdc_client] = GenericFdc
    yield
    generic_search.clear_cache()


def test_helper_calls_do_not_use_visible_limits(owner, friend, usda, label_ai, db_factory):
    label_ai.outcomes = [
        {"query_en": "Peppers, sweet, red"},
        {"names_pl": ["Papryka surowa", "Papryka gotowana"]},
    ]
    found = friend.get("/api/foods/search/generic", params={"q": "papryka"})
    assert found.status_code == 200
    assert count_runs(db_factory, FRIEND) == 2
    assert shown(friend) == {"diet": (0, 10, 10), "coach": (0, 2, 2), "plan": (0, 0, 0)}


def test_exhausted_helper_never_breaks_the_diary(
    owner, friend, usda, label_ai, db_factory, settings
):
    spend(db_factory, FRIEND, "food_query", 60)
    settings.micros_autofill = True
    log_food(friend, TODAY, name="Papryka")  # zapis i zadanie w tle; w środku jest assert 200
    assert friend.get(f"/api/diary/{TODAY}").json()["totals"]["kcal"] == 500
    assert friend.post(f"/api/diary/week/{TODAY}/autofill").status_code == 200
    with db_factory() as db:
        food = db.scalars(select(Food).where(Food.name == "Papryka")).one()
        # Bez śladu sprawdzenia: witaminy uzupełnią się same w kolejnym miesiącu.
        assert food.fdc_checked_at is None and food.name_en is None
        assert db.scalar(select(func.count()).select_from(MealEntry)) == 1
    suggestions = friend.get(f"/api/foods/{food.id}/fdc")
    assert suggestions.status_code == 503 and "po angielsku" in suggestions.json()["detail"]
    assert friend.get("/api/foods/search/generic", params={"q": "ogórek"}).status_code == 503
    assert friend.get("/api/foods/search", params={"q": "papryka"}).json()["foods"]
    assert label_ai.calls == []
    assert count_runs(db_factory, FRIEND) == 60
    label_ai.outcomes = [SOUP]
    assert soup(friend).status_code == 200  # posiłki mają własny limit


def test_usda_names_from_an_exhausted_account_are_not_shared(
    owner, friend, usda, label_ai, db_factory
):
    """Ostatnie tłumaczenie poszło na zapytanie: nazwy zostają angielskie, ale tylko tu."""
    spend(db_factory, FRIEND, "food_query", 59)
    label_ai.outcomes = [{"query_en": "Peppers, sweet, red"}]
    hits = friend.get("/api/foods/search/generic", params={"q": "papryka"}).json()
    assert [h["name"] for h in hits] == [PEPPER.description, PEPPER_BOILED.description]
    label_ai.outcomes = [
        {"query_en": "Peppers, sweet, red"},
        {"names_pl": ["Papryka surowa", "Papryka gotowana"]},
    ]
    hits = owner.get("/api/foods/search/generic", params={"q": "papryka"}).json()
    assert [h["name"] for h in hits] == ["Papryka surowa", "Papryka gotowana"]


# ====================================================================== wywołania naraz


class SlowAi:
    """Model, który odpowiada dopiero na sygnał: dwa żądania trwają jednocześnie."""

    def __init__(self) -> None:
        self.calls, self.go = 0, asyncio.Event()

    async def run(self, task, prompt, schema, images=None):
        self.calls += 1
        await self.go.wait()
        raise AllProvidersFailed(task, [])


def test_parallel_calls_cannot_exceed_the_limit(owner, friend, db_factory):
    spend(db_factory, FRIEND, "meal_photo", 9)

    async def scenario() -> None:
        ai = SlowAi()

        async def call(user_id: int):
            with db_factory() as db:
                return await run_logged(db, user_id, ai, Task.MEAL_PHOTO, "x", None)

        first = asyncio.create_task(call(FRIEND))
        while ai.calls == 0:
            await asyncio.sleep(0.001)
        with pytest.raises(AiLimitExceeded) as denied:
            await call(FRIEND)
        assert (denied.value.message, denied.value.status_code) == (BUSY_MESSAGE, 429)
        assert (denied.value.bucket, denied.value.used, denied.value.limit) == ("diet", 9, 10)
        assert ai.calls == 1
        # Inna grupa i inne konto nie czekają.
        with db_factory() as db:
            async with ai_slot(db, FRIEND, Task.DAY_SUMMARY), ai_slot(db, OWNER, Task.MEAL_PHOTO):
                pass
        ai.go.set()
        with pytest.raises(AllProvidersFailed):
            await first
        # Pierwsze się nie udało, więc miejsce wróciło.
        with db_factory() as db:
            async with ai_slot(db, FRIEND, Task.MEAL_PHOTO):
                pass

    asyncio.run(asyncio.wait_for(scenario(), 20))


def test_waiting_for_the_model_holds_no_connection(tmp_path):
    """Sprawdzenie limitu kończy transakcję: połączenie wraca do puli przed modelem."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.db.models import Base

    engine = create_engine(f"sqlite:///{tmp_path / 'pool.db'}")
    Base.metadata.create_all(engine)

    async def scenario() -> None:
        with sessionmaker(engine)() as db:
            db.add(AppUser(id=1, email="a@b.pl"))
            db.commit()
            async with ai_slot(db, 1, Task.MEAL_PHOTO):
                assert engine.pool.checkedout() == 0

    asyncio.run(scenario())
    engine.dispose()


def test_entry_ids_stay_valid_after_denied_photo(owner, friend, db_factory, label_ai):
    """Odmowa AI nie blokuje ręcznego wpisu."""
    spend(db_factory, FRIEND, "meal_photo", 10)
    assert friend.post("/api/ai/meal/photo", **IMAGE).status_code == 429
    body = {
        "date": str(TODAY),
        "meal_slot": "lunch",
        "amount": 100,
        "source": "text",
        "estimate": {"name": "zupa", "per_100": {"kcal": 50}},
    }
    assert friend.put(f"/api/diary/entries/{uuid.uuid4()}", json=body).status_code == 200
