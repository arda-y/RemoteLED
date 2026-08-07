from time import time
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
from pydantic import BaseModel, field_validator
import random

app = FastAPI()

host = "arda0.net"

app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=["127.0.0.1", "172.22.0.1"])


@app.get("/ip")
async def get_ip(request: Request):
    ip = request.headers.get("X-Forwarded-For", request.client.host)
    return ip


@app.get("/")
async def main_page():
    return FileResponse("led_matrix_editor.html", media_type="text/html")


# --- Table (LED grid state) ---

NUM_PIXELS = 64
MAX_CHANNEL_VALUE = 2  # hard clamp ceiling; matches ledarray/NeoPixel range


class Table(BaseModel):
    table: list[list[int]]

    @field_validator("table")
    @classmethod
    def validate_table(cls, v):
        if len(v) != NUM_PIXELS:
            raise ValueError(
                f"table must have exactly {NUM_PIXELS} entries, got {len(v)}"
            )
        for i, cell in enumerate(v):
            if len(cell) != 3:
                raise ValueError(
                    f"cell {i} must have exactly 3 values (r, g, b), got {len(cell)}"
                )
        return v


# plain list of [r, g, b], one per pixel — matches what loop.py expects to iterate
table = [[0, 0, 0] for _ in range(NUM_PIXELS)]


@app.get("/table")
async def get_table():
    return table


@app.post("/table")
async def update_table(response: Table):
    global table
    # clamp every channel so a bad/malicious payload can't push values past
    # what the device's ratio*brightness multiplication expects (max ~255)
    table = [
        [max(0, min(MAX_CHANNEL_VALUE, channel)) for channel in cell]
        for cell in response.table
    ]
    return {"message": "Table updated successfully"}


# --- File fetch (OTA deployment) ---

# explicit allowlist: purpose -> actual filename on disk.
# prevents path traversal (no raw `file` value ever reaches FileResponse).
FETCHABLE_FILES = {
    "wifi": "wifi.txt",
    "base": "base.py",
    "loop": "loop.py",
}

FETCH_PASSWORD = "micropython"  # TODO: move to env var / secrets file


class PasswordJSON(BaseModel):
    password: str


@app.post("/files/{file}")
async def get_deployable_file(password_json: PasswordJSON, file: str):
    if password_json.password != FETCH_PASSWORD:
        return ""  # deliberately vague, matches original behavior

    if file not in FETCHABLE_FILES:
        raise HTTPException(status_code=404, detail="Unknown file")

    return FileResponse(FETCHABLE_FILES[file], media_type="text/plain")


# --- Chat ---


class ChatMessage(BaseModel):
    message: str
    timestamp: float
    username: str


messages = []


@app.get("/chat")
async def get_chat():
    return messages


@app.post("/chat")
async def post_chat(message: str, request: Request):
    if len(messages) >= 10:
        messages.pop(0)

    ip = request.headers.get("X-Forwarded-For", request.client.host)
    random.seed(ip)
    username = "".join(random.choices("abcdefghijklmnopqrstuvwxyz0123456789", k=6))

    messages.append(
        ChatMessage(message=message[:100], timestamp=time(), username=username)
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=5566)
