# SmartPark — Smart Parking Management System

Production-grade parking operations platform and REST API built with **Python**, **Flask**, **PostgreSQL**, **SQLAlchemy**, **Bootstrap 5**, and **Chart.js**.

## Core Engineering Highlights
- **Concurrency-Safe Slot Allocation:** Uses PostgreSQL row-level locking (`SELECT ... FOR UPDATE`) to prevent double-booking when multiple vehicles arrive simultaneously.
- **Database-Enforced Duplicate Guard:** A PostgreSQL partial unique index (`WHERE status = 'ACTIVE'`) blocks duplicate active tickets for the same license plate at the database layer.
- **Configurable Tariff Engine:** Supports free grace periods, vehicle-category slabs (`2W`, `4W`, `EV`), ceiling-hour rounding, and 24-hour maximum caps editable from the admin console.
- **Real-Time Telemetry Dashboard:** Interactive visual bay grid with instant check-in/out settlement receipts, 7-day revenue bar charts, vehicle mix breakdowns, and peak-hour histograms.

## Local Setup
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python seed.py
python run.py