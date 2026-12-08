# DockQ API (v1)

Base URL: `http://127.0.0.1:5000`. The API is under `/api/v1`. Send JSON
request bodies with `Content-Type: application/json`.

The response examples below were captured from the running local app. IDs,
timestamps, and the records in list responses will differ in another database.

## Endpoints

| Method and path | Purpose | Success | Errors |
| --- | --- | --- | --- |
| `GET /api/v1/services` | List active services | 200 | 404 for an unknown path; 405 for a wrong method |
| `GET /api/v1/tickets` | List tickets, filtered and paged | 200 | 400 invalid status |
| `POST /api/v1/tickets` | Join the queue | 201 + `Location` | 400 invalid JSON body; 409 truck already queued; 422 invalid fields |
| `GET /api/v1/tickets/{id}` | Read a ticket and its queue position | 200 | 404 |
| `PATCH /api/v1/tickets/{id}` | Change ticket status | 200 | 404, 409 disallowed transition, 422 invalid status |
| `DELETE /api/v1/tickets/{id}` | Delete a ticket | 204 | 404 |
| `POST /api/v1/services/{id}/call-next` | Call the next waiting truck for a service | 200 | 404, 409 no waiting truck |
| `GET /api/v1/trucks` | List trucks | 200 | 400 invalid vehicle type |
| `GET /api/v1/trucks/{id}` | Read a truck | 200 | 404 |
| `PATCH /api/v1/trucks/{id}` | Change a truck's vehicle type | 200 | 400 invalid body, 404, 422 invalid vehicle type |

### Error response format

API errors are JSON. The `errors` object is included for field-validation
errors and omitted when it is not needed.

```json
{
  "title": "Invalid ticket.",
  "status": 422,
  "errors": {
    "service_id": "No such service."
  }
}
```

Unexpected server errors return status `500` with
`{"title":"Something went wrong.","status":500}`. The server logs the
underlying exception; its details are not sent to API clients.

## Services

### `GET /api/v1/services`

Lists active services, ordered by name. No parameters.

**200 OK**

```json
[
  {"avg_minutes": 20, "id": 3, "name": "Clean"},
  {"avg_minutes": 30, "id": 1, "name": "Loading"},
  {"avg_minutes": 25, "id": 2, "name": "Unloading"}
]
```

There are no endpoint-specific validation errors. An unknown API path returns
**404 Not Found**:

```json
{"status": 404, "title": "Not Found"}
```

## Tickets

### `GET /api/v1/tickets`

Lists tickets in stable arrival order (`created_at`, then `id`).

**Query parameters**

| Name | Meaning | Default / allowed values |
| --- | --- | --- |
| `status` | Filter by ticket status | `waiting` by default; `waiting`, `called`, `served`, or `left` |
| `service_id` | Filter by service | Optional integer |
| `limit` | Maximum number of results | 20 by default; clamped to 1–100 |
| `offset` | Number of results to skip | 0 by default; negative values become 0 |

**200 OK**

```json
{
  "items": [
    {
      "arrive_by": null,
      "bay": null,
      "called_at": null,
      "created_at": "2026-12-07T05:01:00.405447+00:00",
      "driver_name": "Michael",
      "id": 2,
      "in_line": 1,
      "plate": "4554-DTS",
      "position": 1,
      "service": "Unloading",
      "service_id": 2,
      "status": "waiting",
      "truck_id": 2,
      "vehicle_type": "trailer"
    },
    {
      "arrive_by": null,
      "bay": null,
      "called_at": null,
      "created_at": "2026-12-08T16:45:59.641457+00:00",
      "driver_name": "Alex",
      "id": 3,
      "in_line": 1,
      "plate": "4465-DDD",
      "position": 1,
      "service": "Loading",
      "service_id": 1,
      "status": "waiting",
      "truck_id": 3,
      "vehicle_type": "6-wheeler"
    }
  ],
  "limit": 2,
  "offset": 0,
  "total": 2
}
```

**400 Bad Request** — unknown status:

```json
{"status": 400, "title": "Unknown status 'invalid'."}
```

### `POST /api/v1/tickets`

Adds a truck to a service queue. Each truck can have only one open ticket at
a time.

**JSON body**

| Field | Required | Validation |
| --- | --- | --- |
| `driver_name` | Yes | Non-empty string, up to 80 characters |
| `plate` | Yes | 4–12 letters, digits, spaces, or hyphens |
| `service_id` | Yes | Integer ID of an active service |
| `vehicle_type` | No | `4-wheeler`, `6-wheeler`, `8-wheeler`, `10-wheeler`, `trailer`, or `other`; defaults to `other` |
| `company` | No | String up to 120 characters |

**Example request**

```http
POST /api/v1/tickets
Content-Type: application/json
```

```json
{
  "driver_name": "API docs example",
  "plate": "D6751501",
  "service_id": 3,
  "vehicle_type": "4-wheeler",
  "company": "Docs example"
}
```

**201 Created** · `Location: /api/v1/tickets/4`

```json
{
  "arrive_by": null,
  "bay": null,
  "called_at": null,
  "created_at": "2026-12-08T17:38:21.657111+00:00",
  "driver_name": "API docs example",
  "id": 4,
  "in_line": 1,
  "plate": "D6751501",
  "position": 1,
  "service": "Clean",
  "service_id": 3,
  "status": "waiting",
  "truck_id": 4,
  "vehicle_type": "4-wheeler"
}
```

**400 Bad Request** — body is not a JSON object:

```json
{"status": 400, "title": "Body must be a JSON object."}
```

**422 Unprocessable Content** — invalid field values:

```json
{
  "errors": {
    "driver_name": "Required, up to 80 characters.",
    "plate": "4-12 characters: capital letters, numbers, space or dash.",
    "service_id": "No such service."
  },
  "status": 422,
  "title": "Invalid ticket."
}
```

The API also returns **409 Conflict** if the truck already has a waiting or
called ticket.

### `GET /api/v1/tickets/{id}`

Returns one ticket, including its position and line size when it is waiting.

**Path parameter:** `id` — integer ticket ID.

**200 OK**

```json
{
  "arrive_by": null,
  "bay": null,
  "called_at": null,
  "created_at": "2026-12-08T17:38:21.657111+00:00",
  "driver_name": "API docs example",
  "id": 4,
  "in_line": 1,
  "plate": "D6751501",
  "position": 1,
  "service": "Clean",
  "service_id": 3,
  "status": "waiting",
  "truck_id": 4,
  "vehicle_type": "4-wheeler"
}
```

**404 Not Found**

```json
{"status": 404, "title": "Not Found"}
```

### `PATCH /api/v1/tickets/{id}`

Changes a ticket's status. Allowed transitions:

- `waiting` → `called` or `left`
- `called` → `served`, `left`, or `waiting`

**Path parameter:** `id` — integer ticket ID.

**JSON body:** required `status`; optional `bay` (used when changing to
`called`, up to 20 characters).

**Example request**

```json
{"status": "served"}
```

**200 OK**

```json
{
  "arrive_by": null,
  "bay": "Docs",
  "called_at": "2026-12-08T17:38:21.684002+00:00",
  "created_at": "2026-12-08T17:38:21.657111+00:00",
  "driver_name": "API docs example",
  "id": 4,
  "in_line": null,
  "plate": "D6751501",
  "position": null,
  "service": "Clean",
  "service_id": 3,
  "status": "served",
  "truck_id": 4,
  "vehicle_type": "4-wheeler"
}
```

**409 Conflict** — transition is not allowed:

```json
{"status": 409, "title": "Cannot go from waiting to served."}
```

Missing or unsupported status values return **422**; an unknown ticket ID
returns **404**.

### `DELETE /api/v1/tickets/{id}`

Permanently deletes a ticket.

**Path parameter:** `id` — integer ticket ID.

**204 No Content** — successful deletion; the response body is empty.

**404 Not Found** — ticket does not exist:

```json
{"status": 404, "title": "Not Found"}
```

### `POST /api/v1/services/{id}/call-next`

Calls the oldest waiting ticket for a service. The row is locked while the
status is changed, so concurrent calls do not select the same waiting ticket.

**Path parameter:** `id` — integer service ID.

**Optional JSON body:** `{"bay": "Bay 2"}`.

**200 OK**

```json
{
  "arrive_by": null,
  "bay": "Docs",
  "called_at": "2026-12-08T17:38:21.684002+00:00",
  "created_at": "2026-12-08T17:38:21.657111+00:00",
  "driver_name": "API docs example",
  "id": 4,
  "in_line": null,
  "plate": "D6751501",
  "position": null,
  "service": "Clean",
  "service_id": 3,
  "status": "called",
  "truck_id": 4,
  "vehicle_type": "4-wheeler"
}
```

**409 Conflict** — no waiting ticket exists:

```json
{"status": 409, "title": "No one is waiting for this service."}
```

An unknown service ID returns **404 Not Found**:

```json
{"status": 404, "title": "Not Found"}
```

## Trucks

### `GET /api/v1/trucks`

Lists trucks in stable plate/ID order.

**Query parameters:** optional `vehicle_type` (one of the supported vehicle
types), `limit` (default 20, clamped to 1–100), and `offset` (default 0,
negative values become 0).

**200 OK**

```json
{
  "items": [
    {
      "company": "MSU-IIT",
      "id": 3,
      "plate": "4465-DDD",
      "vehicle_type": "6-wheeler"
    },
    {
      "company": "MSU-IIT",
      "id": 1,
      "plate": "4545-DSD",
      "vehicle_type": "10-wheeler"
    }
  ],
  "limit": 2,
  "offset": 0,
  "total": 3
}
```

**400 Bad Request** — unknown vehicle type:

```json
{"status": 400, "title": "Unknown vehicle_type 'spaceship'."}
```

### `GET /api/v1/trucks/{id}`

Returns one truck.

**Path parameter:** `id` — integer truck ID.

**200 OK**

```json
{
  "company": "MSU-IIT",
  "id": 3,
  "plate": "4465-DDD",
  "vehicle_type": "6-wheeler"
}
```

**404 Not Found**

```json
{"status": 404, "title": "Not Found"}
```

### `PATCH /api/v1/trucks/{id}`

Changes a truck's vehicle type.

**Path parameter:** `id` — integer truck ID.

**JSON body:** required `vehicle_type`, one of `4-wheeler`, `6-wheeler`,
`8-wheeler`, `10-wheeler`, `trailer`, or `other`.

**200 OK**

```json
{
  "company": "MSU-IIT",
  "id": 3,
  "plate": "4465-DDD",
  "vehicle_type": "6-wheeler"
}
```

**400 Bad Request** — body is not a JSON object:

```json
{"status": 400, "title": "Body must be a JSON object."}
```

**422 Unprocessable Content** — unsupported vehicle type:

```json
{
  "errors": {
    "vehicle_type": "Must be one of ['4-wheeler', '6-wheeler', '8-wheeler', '10-wheeler', 'trailer', 'other']."
  },
  "status": 422,
  "title": "Invalid truck."
}
```

An unknown truck ID returns **404 Not Found**.
