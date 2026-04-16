"""Tests for Data Element endpoints."""
import pytest
from fastapi import status


@pytest.fixture
def dataset(client):
    return client.post("/datasets/", json={"name": "Customer", "description": "Customer data"}).json()


class TestAddDataElement:
    def test_add_element_success(self, client, dataset):
        resp = client.post(
            f"/datasets/{dataset['id']}/elements/",
            json={
                "name": "email",
                "data_type": "email",
                "is_pii": True,
                "is_required": True,
                "description": "Primary contact email",
            },
        )
        assert resp.status_code == status.HTTP_201_CREATED
        body = resp.json()
        assert body["name"] == "email"
        assert body["data_type"] == "email"
        assert body["is_pii"] is True
        assert body["is_required"] is True
        assert body["dataset_id"] == dataset["id"]
        assert "id" in body

    def test_all_data_types_accepted(self, client, dataset):
        types = ["string", "integer", "float", "boolean", "date", "datetime", "email", "phone"]
        for i, dtype in enumerate(types):
            resp = client.post(
                f"/datasets/{dataset['id']}/elements/",
                json={"name": f"field_{i}", "data_type": dtype},
            )
            assert resp.status_code == status.HTTP_201_CREATED, f"Failed for type: {dtype}"

    def test_add_element_with_retention(self, client, dataset):
        resp = client.post(
            f"/datasets/{dataset['id']}/elements/",
            json={"name": "date_of_birth", "data_type": "date", "is_pii": True, "retention_days": 365},
        )
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.json()["retention_days"] == 365

    def test_duplicate_name_in_same_dataset_returns_409(self, client, dataset):
        """Business rule: element names must be unique within a dataset."""
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "email", "data_type": "email"})
        resp = client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "email", "data_type": "string"})
        assert resp.status_code == status.HTTP_409_CONFLICT

    def test_same_element_name_allowed_across_datasets(self, client, dataset):
        """Element name uniqueness is scoped to the dataset, not globally."""
        other_ds = client.post("/datasets/", json={"name": "Order"}).json()
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "email", "data_type": "email"})
        resp = client.post(f"/datasets/{other_ds['id']}/elements/", json={"name": "email", "data_type": "email"})
        assert resp.status_code == status.HTTP_201_CREATED

    def test_invalid_data_type_returns_422(self, client, dataset):
        resp = client.post(
            f"/datasets/{dataset['id']}/elements/",
            json={"name": "field1", "data_type": "unknown_type"},
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_invalid_retention_days_returns_422(self, client, dataset):
        resp = client.post(
            f"/datasets/{dataset['id']}/elements/",
            json={"name": "field1", "data_type": "string", "retention_days": 0},
        )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_add_element_to_nonexistent_dataset_returns_404(self, client):
        resp = client.post(
            "/datasets/ghost-id/elements/",
            json={"name": "email", "data_type": "email"},
        )
        assert resp.status_code == status.HTTP_404_NOT_FOUND


class TestListDataElements:
    def test_returns_all_elements(self, client, dataset):
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "email", "data_type": "email"})
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "age", "data_type": "integer"})
        resp = client.get(f"/datasets/{dataset['id']}/elements/")
        assert resp.status_code == status.HTTP_200_OK
        assert len(resp.json()) == 2

    def test_filter_by_pii(self, client, dataset):
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "email", "data_type": "email", "is_pii": True})
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "age", "data_type": "integer", "is_pii": False})
        resp = client.get(f"/datasets/{dataset['id']}/elements/?is_pii=true")
        results = resp.json()
        assert len(results) == 1
        assert results[0]["name"] == "email"

    def test_filter_by_data_type(self, client, dataset):
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "email", "data_type": "email"})
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "age", "data_type": "integer"})
        resp = client.get(f"/datasets/{dataset['id']}/elements/?data_type=integer")
        results = resp.json()
        assert len(results) == 1
        assert results[0]["name"] == "age"

    def test_filter_by_required(self, client, dataset):
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "email", "data_type": "email", "is_required": True})
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "nickname", "data_type": "string", "is_required": False})
        resp = client.get(f"/datasets/{dataset['id']}/elements/?is_required=true")
        assert len(resp.json()) == 1

    def test_search_by_name(self, client, dataset):
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "email_address", "data_type": "email"})
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "age", "data_type": "integer"})
        resp = client.get(f"/datasets/{dataset['id']}/elements/?search=email")
        results = resp.json()
        assert len(results) == 1
        assert results[0]["name"] == "email_address"

    def test_combined_filters(self, client, dataset):
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "email", "data_type": "email", "is_pii": True})
        client.post(f"/datasets/{dataset['id']}/elements/", json={"name": "phone", "data_type": "phone", "is_pii": True})
        resp = client.get(f"/datasets/{dataset['id']}/elements/?data_type=email&is_pii=true")
        results = resp.json()
        assert len(results) == 1
        assert results[0]["name"] == "email"

    def test_list_on_nonexistent_dataset_returns_404(self, client):
        resp = client.get("/datasets/ghost-id/elements/")
        assert resp.status_code == status.HTTP_404_NOT_FOUND


class TestGetDataElement:
    def test_get_element(self, client, dataset):
        el = client.post(
            f"/datasets/{dataset['id']}/elements/",
            json={"name": "email", "data_type": "email"},
        ).json()
        resp = client.get(f"/datasets/{dataset['id']}/elements/{el['id']}")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["name"] == "email"

    def test_element_not_found_returns_404(self, client, dataset):
        resp = client.get(f"/datasets/{dataset['id']}/elements/ghost-id")
        assert resp.status_code == status.HTTP_404_NOT_FOUND


class TestDeleteDataElement:
    def test_delete_element(self, client, dataset):
        el = client.post(
            f"/datasets/{dataset['id']}/elements/",
            json={"name": "email", "data_type": "email"},
        ).json()
        resp = client.delete(f"/datasets/{dataset['id']}/elements/{el['id']}")
        assert resp.status_code == status.HTTP_204_NO_CONTENT

    def test_deleted_element_not_found(self, client, dataset):
        el = client.post(
            f"/datasets/{dataset['id']}/elements/",
            json={"name": "email", "data_type": "email"},
        ).json()
        client.delete(f"/datasets/{dataset['id']}/elements/{el['id']}")
        resp = client.get(f"/datasets/{dataset['id']}/elements/{el['id']}")
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_delete_nonexistent_element_returns_404(self, client, dataset):
        resp = client.delete(f"/datasets/{dataset['id']}/elements/ghost-id")
        assert resp.status_code == status.HTTP_404_NOT_FOUND
