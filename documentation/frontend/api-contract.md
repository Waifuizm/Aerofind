# API Contract (proposal, to be agreed with the backend developer)

| Method | Path | Request | Response |
|---|---|---|---|
| POST | /api/login | JSON {username, password} | {token} |
| GET | /api/stats | - | {total, lost, found, returned} |
| GET | /api/items?q=&status=&category= | - | [item] (newest first) |
| GET | /api/items/{id} | - | item |
| POST | /api/items | multipart: title, category, location, date, description, contact, status, photo (optional) | item |
| PUT | /api/items/{id} | JSON {status} | item |
| DELETE | /api/items/{id} | - | {} |

item = {id, title, category, status, location, date, description, contact, image_url}

- status: lost | found | returned
- Errors: {"error": "message"} with a 4xx/5xx code
- Auth header: Authorization: Bearer <token>
- The backend must check the token on PUT, DELETE and stats. Hiding buttons in the UI is not security.
- Contact emails are personal data: the backend should return them only to logged-in staff.
