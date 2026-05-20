# Wandr — Travel Planner Web App

A full-stack travel planner built with Python (Flask) and SQLite.

---

## Features
- User registration & login (password hashing with Werkzeug)
- Create, edit, delete trips
- Day-by-day itinerary management
- Expense tracker with category breakdown
- Fully responsive UI

---

## Setup & Run

### 1. Install Dependencies
```bash
pip install flask werkzeug
```

### 2. Run the App
```bash
cd travel_planner
python app.py
```

### 3. Open in Browser
```
http://127.0.0.1:5000
```

The SQLite database (`travel_planner.db`) is created automatically on first run.

---

## Project Structure
```
travel_planner/
├── app.py                  # Main Flask application
├── requirements.txt
├── travel_planner.db       # Auto-created SQLite database
└── templates/
    ├── base.html           # Shared layout & nav
    ├── home.html           # Landing page
    ├── auth.html           # Login / Register
    ├── dashboard.html      # Trip list
    ├── create_trip.html    # Create / Edit trip form
    └── trip_detail.html    # Itinerary + Budget tabs
```

---

## Database Schema
- **users** — user_id, name, email, password (hashed)
- **trips** — trip_id, user_id, trip_name, destination, start_date, end_date
- **itinerary** — itinerary_id, trip_id, day_no, place, description
- **expenses** — expense_id, trip_id, category, amount, date, note
