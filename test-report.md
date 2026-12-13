# Test report

Run `cd backend && pytest -q` and replace this note with the exact output, date, Python version, database dialect, and any failures. Do not mark tests as passing until the command has been executed locally.

## Included test coverage
- Booking creates a record and decrements available seats.
- Overbooking is rejected without changing inventory.
- Cancellation restores seats and cannot be repeated.
- Event codes are unique.
- Non-admin users cannot create events.
