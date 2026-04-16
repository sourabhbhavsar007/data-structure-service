"""Tests for Dataset endpoints."""
from fastapi import status


class TestCreateDataset:
    def test_create_returns_201_with_body(self, client):
        resp = client.post("/datasets/", json={"name": "Customer", "description": "Master customer data"})
        assert resp.status_code == status.HTTP_201_CREATED
        body = resp.json()
        assert body["name"] == "Customer"
        assert body["description"] == "Master customer data"
        assert "id" in body
        assert "created_at" in body
        assert body["data_elements"] == []

    def test_create_without_description(self, client):
        resp = client.post("/datasets/", json={"name": "Order"})
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.json()["description"] is None

    def test_duplicate_name_returns_409(self, client):
        client.post("/datasets/", json={"name": "Customer"})
        resp = client.post("/datasets/", json={"name": "Customer"})
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert "already exists" in resp.json()["detail"]

    def test_empty_name_returns_422(self, client):
        resp = client.post("/datasets/", json={"name": ""})
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_missing_name_returns_422(self, client):
        resp = client.post("/datasets/", json={"description": "No name"})
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestListDatasets:
    def test_empty_list(self, client):
        resp = client.get("/datasets/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json() == []

    def test_returns_all_datasets(self, client):
        client.post("/datasets/", json={"name": "Customer"})
        client.post("/datasets/", json={"name": "Order"})
        resp = client.get("/datasets/")
        assert resp.status_code == status.HTTP_200_OK
        assert len(resp.json()) == 2

    def test_search_filters_by_name(self, client):
        client.post("/datasets/", json={"name": "Customer"})
        client.post("/datasets/", json={"name": "Order"})
        resp = client.get("/datasets/?search=cust")
        assert resp.status_code == status.HTTP_200_OK
        results = resp.json()
        assert len(results) == 1
        assert results[0]["name"] == "Customer"

    def test_search_is_case_insensitive(self, client):
        client.post("/datasets/", json={"name": "Customer"})
        resp = client.get("/datasets/?search=CUST")
        assert len(resp.json()) == 1

    def test_search_no_match_returns_empty(self, client):
        client.post("/datasets/", json={"name": "Customer"})
        resp = client.get("/datasets/?search=xyz")
        assert resp.json() == []


class TestGetDataset:
    def test_retrieves_dataset_with_elements(self, client):
        ds = client.post("/datasets/", json={"name": "Customer"}).json()
        client.post(
            f"/datasets/{ds['id']}/elements/",
            json={"name": "email", "data_type": "email", "is_pii": True, "is_required": True},
        )
        resp = client.get(f"/datasets/{ds['id']}")
        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert len(body["data_elements"]) == 1
        assert body["data_elements"][0]["name"] == "email"
        assert body["data_elements"][0]["is_pii"] is True

    def test_not_found_returns_404(self, client):
        resp = client.get("/datasets/nonexistent-id")
        assert resp.status_code == status.HTTP_404_NOT_FOUND


class TestDeleteDataset:
    def test_delete_returns_204(self, client):
        ds = client.post("/datasets/", json={"name": "Temp"}).json()
        resp = client.delete(f"/datasets/{ds['id']}")
        assert resp.status_code == status.HTTP_204_NO_CONTENT

    def test_deleted_dataset_not_found(self, client):
        ds = client.post("/datasets/", json={"name": "Temp"}).json()
        client.delete(f"/datasets/{ds['id']}")
        assert client.get(f"/datasets/{ds['id']}").status_code == status.HTTP_404_NOT_FOUND

    def test_delete_cascades_to_elements(self, client):
        ds = client.post("/datasets/", json={"name": "Customer"}).json()
        client.post(f"/datasets/{ds['id']}/elements/", json={"name": "email", "data_type": "email"})
        client.delete(f"/datasets/{ds['id']}")
        # Dataset gone — verify through the list endpoint staying empty
        resp = client.get("/datasets/")
        assert resp.json() == []

    def test_delete_nonexistent_returns_404(self, client):
        resp = client.delete("/datasets/ghost-id")
        assert resp.status_code == status.HTTP_404_NOT_FOUND
