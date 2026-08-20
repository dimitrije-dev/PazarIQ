from datetime import date
from decimal import Decimal

import pytest

from app.services.alert_service import AlertService
from app.services.brand_service import BrandService


def row(product_id, retailer, price, day=date(2026, 8, 8), name="Corn cakes"):
    return {"product_id": product_id, "ean": str(product_id), "product_name": name, "retailer": retailer,
            "price_list_date": day, "effective_price": Decimal(str(price))}


def change(product_id, retailer, previous, now):
    item = row(product_id, retailer, now)
    item["previous_price"] = Decimal(str(previous))
    item["percentage_change"] = (Decimal(str(now)) - Decimal(str(previous))) / Decimal(str(previous)) * 100
    return item


@pytest.fixture
def brand_id(database):
    return BrandService(database).get_selected_brand().id


def test_price_below_triggers_only_under_the_threshold(database, brand_id):
    service = AlertService(database)
    service.add_alert(brand_id, "price_below", 200)
    hits = service.evaluate(brand_id, [row(1, "A", 189), row(2, "B", 220)], [])
    assert len(hits) == 1
    assert "189.00 RSD at A" in hits[0].message


def test_the_same_fact_is_reported_once(database, brand_id):
    service = AlertService(database)
    service.add_alert(brand_id, "price_below", 200)
    current = [row(1, "A", 189)]
    assert len(service.evaluate(brand_id, current, [])) == 1
    assert service.evaluate(brand_id, current, []) == []


def test_percentage_rules_respect_direction(database, brand_id):
    service = AlertService(database)
    service.add_alert(brand_id, "drop_percent", 5)
    changes = [change(1, "A", 200, 180), change(2, "A", 100, 110)]
    hits = service.evaluate(brand_id, [], changes)
    assert len(hits) == 1
    assert hits[0].product_name == "Corn cakes"


def test_scope_limits_an_alert_to_one_retailer(database, brand_id):
    service = AlertService(database)
    service.add_alert(brand_id, "price_below", 200, retailer="B")
    hits = service.evaluate(brand_id, [row(1, "A", 100), row(2, "B", 150)], [])
    assert [hit.retailer for hit in hits] == ["B"]


def test_paused_alerts_are_skipped(database, brand_id):
    service = AlertService(database)
    alert = service.add_alert(brand_id, "price_below", 200)
    service.set_active(alert.id, False)
    assert service.evaluate(brand_id, [row(1, "A", 100)], []) == []


def test_rejects_an_unknown_rule_and_a_useless_threshold(database, brand_id):
    service = AlertService(database)
    with pytest.raises(ValueError):
        service.add_alert(brand_id, "price_teleports", 10)
    with pytest.raises(ValueError):
        service.add_alert(brand_id, "price_below", 0)
