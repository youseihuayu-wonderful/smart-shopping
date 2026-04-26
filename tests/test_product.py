"""Tests for the unified Product schema."""

from src.models.product import Product


def _valid_product(**overrides):
    defaults = {
        "name": "TaylorMade Qi35 Driver",
        "price": 599.99,
        "source": "secondswing",
        "source_url": "https://www.2ndswing.com/golf-clubs/drivers/taylormade-qi35",
        "source_product_id": "qi35-dvr",
        "brand": "TaylorMade",
        "rating": 4.7,
        "review_count": 1250,
        "category": "golf_drivers",
    }
    defaults.update(overrides)
    return Product(**defaults)


class TestProductValidation:
    def test_valid_product(self):
        p = _valid_product()
        assert p.is_valid

    def test_missing_name(self):
        p = _valid_product(name="")
        assert not p.is_valid
        assert "name is required" in p.validate()

    def test_negative_price(self):
        p = _valid_product(price=-10)
        assert not p.is_valid
        assert "price must be non-negative" in p.validate()

    def test_zero_price_is_valid(self):
        p = _valid_product(price=0)
        assert p.is_valid

    def test_invalid_source(self):
        p = _valid_product(source="ebay")
        assert not p.is_valid
        assert any("source" in e for e in p.validate())

    def test_valid_sources(self):
        for source in ["secondswing", "carlsgolfland", "golfdiscount"]:
            p = _valid_product(source=source)
            assert p.is_valid

    def test_rating_out_of_range(self):
        p = _valid_product(rating=5.5)
        assert not p.is_valid

    def test_rating_none_is_valid(self):
        p = _valid_product(rating=None)
        assert p.is_valid

    def test_negative_review_count(self):
        p = _valid_product(review_count=-1)
        assert not p.is_valid

    def test_invalid_category(self):
        p = _valid_product(category="shoes")
        assert not p.is_valid


class TestProductDiscount:
    def test_discount_percent(self):
        p = _valid_product(price=249.99, original_price=349.99)
        assert p.discount_percent is not None
        assert abs(p.discount_percent - 28.6) < 0.1

    def test_no_discount(self):
        p = _valid_product(price=299.99, original_price=None)
        assert p.discount_percent is None

    def test_no_discount_when_same_price(self):
        p = _valid_product(price=299.99, original_price=299.99)
        assert p.discount_percent is None


class TestProductDict:
    def test_to_dict_has_all_fields(self):
        p = _valid_product()
        d = p.to_dict()
        assert d["name"] == "TaylorMade Qi35 Driver"
        assert d["price"] == 599.99
        assert d["source"] == "secondswing"
        assert d["brand"] == "TaylorMade"
        assert d["discount_percent"] is None

    def test_to_dict_with_computed_fields(self):
        p = _valid_product()
        p.price_rank = 1
        p.quality_score = 0.95
        p.value_score = 0.88
        d = p.to_dict()
        assert d["price_rank"] == 1
        assert d["quality_score"] == 0.95
        assert d["value_score"] == 0.88
