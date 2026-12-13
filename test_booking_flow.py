from datetime import datetime, timedelta, timezone

def event_payload(code="EVT-001", seats=5):
    return {"code":code,"name":"Original Live","venue":"Bengaluru Arena","category":"concert",
            "starts_at":(datetime.now(timezone.utc)+timedelta(days=20)).isoformat(),
            "ticket_price":500,"seats_available":seats}

def auth(token): return {"Authorization":f"Bearer {token}"}

def test_booking_reduces_inventory_and_records_total(client, user_token, admin_token):
    event = client.post("/api/events", json=event_payload(), headers=auth(admin_token)).json()
    response = client.post(f"/api/events/{event['id']}/book", json={"tickets":2}, headers=auth(user_token))
    assert response.status_code == 201
    assert response.json()["total_price"] == 1000
    assert client.get("/api/events", headers=auth(user_token)).json()[0]["seats_available"] == 3

def test_overbooking_does_not_change_inventory(client, user_token, admin_token):
    event = client.post("/api/events", json=event_payload(seats=1), headers=auth(admin_token)).json()
    response = client.post(f"/api/events/{event['id']}/book", json={"tickets":2}, headers=auth(user_token))
    assert response.status_code == 400
    assert client.get("/api/events").json()[0]["seats_available"] == 1

def test_cancel_returns_seats_and_cannot_repeat(client, user_token, admin_token):
    event = client.post("/api/events", json=event_payload(), headers=auth(admin_token)).json()
    booking = client.post(f"/api/events/{event['id']}/book", json={"tickets":2}, headers=auth(user_token)).json()
    assert client.post(f"/api/bookings/{booking['id']}/cancel", headers=auth(user_token)).status_code == 200
    assert client.post(f"/api/bookings/{booking['id']}/cancel", headers=auth(user_token)).status_code == 409
    assert client.get("/api/events").json()[0]["seats_available"] == 5

def test_event_code_must_be_unique(client, admin_token):
    payload = event_payload()
    assert client.post("/api/events", json=payload, headers=auth(admin_token)).status_code == 201
    assert client.post("/api/events", json=payload, headers=auth(admin_token)).status_code == 409

def test_admin_routes_are_protected(client, user_token):
    assert client.post("/api/events", json=event_payload(), headers=auth(user_token)).status_code == 403
