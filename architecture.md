# Architecture

React SPA -> FastAPI REST API -> SQLAlchemy ORM -> persistent SQLite/MySQL database.

Authentication: password hashes are stored with bcrypt; JWT bearer tokens identify users. Admin authorization is a separate dependency. Booking validates event existence, event start time, requested ticket count, and inventory. The inventory decrement is expressed as a conditional SQL update so two requests cannot both consume the same remaining seats. Booking cancellation verifies ownership and status, checks the event start boundary, restores inventory, and marks the record cancelled in one transaction.

Core entities:
- User: email, name, password hash, role.
- Event: unique code, descriptive fields, start time, price, seats available.
- Booking: user, event, ticket count, total price snapshot, booking timestamp, status.
