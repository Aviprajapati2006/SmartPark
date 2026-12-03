def test_checkin_duplicate_and_checkout_flow(auth_client):
    # 1. Valid check-in allocates B-01
    res1 = auth_client.post(
        "/api/v1/sessions/check-in",
        json={"vehicle_number": "GJ06AB1234", "vehicle_type": "4W"},
    )
    assert res1.status_code == 201
    body = res1.get_json()
    assert body["slot_code"] == "B-01"

    # 2. Duplicate active check-in is rejected with 409 Conflict
    res_dup = auth_client.post(
        "/api/v1/sessions/check-in",
        json={"vehicle_number": "gj06 ab 1234", "vehicle_type": "4W"},
    )
    assert res_dup.status_code == 409

    # 3. Full capacity for 4W returns 409 Conflict
    res_full = auth_client.post(
        "/api/v1/sessions/check-in",
        json={"vehicle_number": "GJ06ZZ9999", "vehicle_type": "4W"},
    )
    assert res_full.status_code == 409

    # 4. Checkout releases B-01 back to AVAILABLE
    res_out = auth_client.post(
        "/api/v1/sessions/check-out",
        json={"session_id": body["id"]},
    )
    assert res_out.status_code == 200
    assert res_out.get_json()["status"] == "COMPLETED"

    slots = auth_client.get("/api/v1/slots").get_json()
    b01 = next(s for s in slots if s["slot_code"] == "B-01")
    assert b01["status"] == "AVAILABLE"


def test_maintenance_slot_not_allocated(auth_client):
    res = auth_client.post(
        "/api/v1/sessions/check-in",
        json={"vehicle_number": "GJ01EV0001", "vehicle_type": "EV"},
    )
    assert res.status_code == 409
