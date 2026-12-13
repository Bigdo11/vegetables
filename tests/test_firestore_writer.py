from unittest.mock import MagicMock

import pandas as pd

from predict import firestore_writer


def _df():
    dates = pd.date_range("2026-06-01", periods=100, freq="D")
    prices = [1000 + i for i in range(100)]
    return pd.DataFrame({"date": dates, "retail_price": prices})


def test_build_item_doc_shape():
    doc = firestore_writer.build_item_doc(
        "211", "배추", _df(),
        predictions={"7d": {"price": 1200.0, "change_pct": 1.5}},
    )
    assert doc["item_name"] == "배추"
    assert doc["category"] == "채소류"
    assert doc["unit"] == "1kg"
    assert doc["price_krw"] == 1099
    assert doc["change_pct"] != 0.0
    assert len(doc["history"]) <= 90
    assert doc["predictions"]["7d"]["price"] == 1200.0


def test_build_item_doc_handles_null_predictions():
    doc = firestore_writer.build_item_doc("232", "마늘", _df(), predictions=None)
    assert doc["predictions"] is None


def test_upsert_items_writes_batch_set_per_item():
    fake_batch = MagicMock()
    fake_doc_ref = MagicMock()
    fake_collection = MagicMock()
    fake_collection.document.return_value = fake_doc_ref
    fake_db = MagicMock()
    fake_db.batch.return_value = fake_batch
    fake_db.collection.return_value = fake_collection

    docs = {"211": {"item_name": "배추"}}
    firestore_writer.upsert_items(fake_db, docs)

    fake_collection.document.assert_called_once_with("211")
    fake_batch.set.assert_called_once_with(fake_doc_ref, {"item_name": "배추"})
    fake_batch.commit.assert_called_once()
