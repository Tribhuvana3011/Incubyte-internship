# Backend API

## Setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```
API docs: http://localhost:8000/docs

SQLite is a persistent database file for easy local setup. For MySQL, install `pymysql`, create a database, and set `DATABASE_URL=mysql+pymysql://user:password@localhost:3306/event_booking`.

To create an admin, register normally, then promote the account in the database:
```sql
UPDATE users SET role='admin' WHERE email='admin@example.com';
```
Never expose public admin self-registration in production.

## Tests
```bash
pytest -q
```
