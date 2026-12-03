import pytest
from app import create_app
from app.extensions import db
from app.models.parking import Admin, ParkingSlot
from app.services.billing_service import ensure_default_tariffs


@pytest.fixture()
def app():
    app = create_app("testing")
    with app.app_context():
        db.drop_all()
        db.create_all()
        ensure_default_tariffs()

        admin = Admin(username="admin", full_name="Test Admin")
        admin.set_password("Admin@123")
        db.session.add(admin)

        db.session.add_all([
            ParkingSlot(slot_code="B-01", floor_zone="Zone B (4W)", vehicle_type="4W", status="AVAILABLE"),
            ParkingSlot(slot_code="C-01", floor_zone="Zone C (EV)", vehicle_type="EV", status="MAINTENANCE"),
        ])
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def auth_client(app):
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["admin_id"] = 1
        sess["admin_name"] = "Test Admin"
    return client
