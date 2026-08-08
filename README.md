# Material Issue Tracker

A Flask-based web application for tracking material issues, returns, and inventory records.

## Features
- User authentication & role management (Admin/User)
- Material issuance request forms & preview
- Record tracking and search filters
- Excel export functionality (`exports/`)
- Log system (`system.log`)

## Quick Start & Setup

### 1. Clone the repository
```bash
git clone https://github.com/priyam-ray/MaterialIssueTracker.git
cd MaterialIssueTracker
```

### 2. Set up virtual environment & dependencies
```bash
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

pip install flask pandas openpyxl werkzeug
```

### 3. Initialize fresh database
The database (`material_issues.db`) is excluded from Git to keep user data private. Initialize a fresh local database by running:
```bash
python init_db.py
```
*This creates the database tables and a default admin user:*
- **Username:** `admin`
- **Password:** `admin123`

### 4. Run the Application
```bash
python app.py
```
Open your browser at `http://127.0.0.1:5000`.
