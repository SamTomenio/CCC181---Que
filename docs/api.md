# DockQ API (v1)

Base URL: `http://127.0.0.1:5000`. All bodies are JSON. Every error has the shape `{ "title": ..., "status": ..., "errors": { ... } }`.

> Replace every **PASTE** block with the real response from Postman, so the examples are exactly what the API returns.

| Method and path | Purpose | Success | Errors |
| --- | --- | --- | --- |
| `GET /api/v1/services` | List active services | 200 | 404 (wrong path) |
| `GET /api/v1/tickets` | List tickets, filtered and paged | 200 | 400 unknown status |
| `POST /api/v1/tickets` | Join the queue | 201 + Location | 400 not JSON, 409 truck already queued, 422 bad values |
| `GET /api/v1/tickets/{id}` | One ticket with its position | 200 | 404 |
| `PATCH /api/v1/tickets/{id}` | Change status: waiting to called or left; called to served, left or waiting | 200 | 404, 409 not allowed, 422 bad status |
| `DELETE /api/v1/tickets/{id}` | Remove a mistaken ticket | 204 | 404 |
| `POST /api/v1/services/{id}/call-next` | Call the oldest waiting truck for a service (row-locked) | 200 | 404, 409 nobody waiting |
| `GET /api/v1/trucks` | List trucks | 200 | 400 unknown vehicle type |
| `GET /api/v1/trucks/{id}` | One truck | 200 | 404 |
| `PATCH /api/v1/trucks/{id}` | Correct a truck's vehicle type | 200 | 400, 404, 422 |

### GET /api/v1/services

List active services.

**Parameters:** none

**Success (200):**

```json
PASTE the real response
```

**Error (404 (wrong path)):**

```json
PASTE the real error response
```

### GET /api/v1/tickets

List tickets, filtered and paged.

**Parameters:** query: `status` (waiting, called, served, left; default waiting), `service_id`, `limit` (1-100, default 20), `offset`

**Success (200):**

```json
PASTE the real response
```

**Error (400 unknown status):**

```json
PASTE the real error response
```

### POST /api/v1/tickets

Join the queue.

**Parameters:** body: `driver_name`, `plate`, `service_id` (required); `vehicle_type`, `company` (optional)

**Success (201 + Location):**

```json
PASTE the real response
```

**Error (400 not JSON):**

```json
PASTE the real error response
```

### GET /api/v1/tickets/{id}

One ticket with its position.

**Parameters:** path: `id`

**Success (200):**

```json
PASTE the real response
```

**Error (404):**

```json
PASTE the real error response
```

### PATCH /api/v1/tickets/{id}

Change status: waiting to called or left; called to served, left or waiting. `bay` is optional when calling.

**Parameters:** body: `status`, optional `bay`

**Success (200):**

```json
PASTE the real response
```

**Error (404):**

```json
PASTE the real error response
```

### DELETE /api/v1/tickets/{id}

Remove a mistaken ticket.

**Parameters:** path: `id`

**Success (204):**

```json
PASTE the real response
```

**Error (404):**

```json
PASTE the real error response
```

### POST /api/v1/services/{id}/call-next

Call the oldest waiting truck for a service (row-locked).

**Parameters:** path: `id`; optional body `bay`

**Success (200):**

```json
PASTE the real response
```

**Error (404):**

```json
PASTE the real error response
```

### GET /api/v1/trucks

List trucks.

**Parameters:** query: `vehicle_type`, `limit`, `offset`

**Success (200):**

```json
PASTE the real response
```

**Error (400 unknown vehicle type):**

```json
PASTE the real error response
```

### GET /api/v1/trucks/{id}

One truck.

**Parameters:** path: `id`

**Success (200):**

```json
PASTE the real response
```

**Error (404):**

```json
PASTE the real error response
```

### PATCH /api/v1/trucks/{id}

Correct a truck's vehicle type.

**Parameters:** body: `vehicle_type`

**Success (200):**

```json
PASTE the real response
```

**Error (400):**

```json
PASTE the real error response
```