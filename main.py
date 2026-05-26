from time import time
from fastapi import FastAPI
from fastapi.responses import FileResponse
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
from pydantic import BaseModel
from fastapi import Request
import random


class Table(BaseModel):
    table: list[list[int]]


app = FastAPI()

host = "arda0.net"

# working behind a reverse proxy, so if the request is coming from the reverse proxy, we need to check the X-Forwarded-For header
app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=["127.0.0.1", "172.22.0.1"])


@app.get("/ip")
async def get_ip(request: Request):
    # all traffic is coming from the reverse proxy, so we need to check the X-Forwarded-For header
    ip = request.headers.get("X-Forwarded-For", request.client.host)
    return ip


@app.get("/")
async def main_page():
    # serve led_matrix_editor.html
    return FileResponse("led_matrix_editor.html", media_type="text/html")


table = {
    # "0": [0,0,0], ... 64 entries
}

for i in range(64):
    table[str(i)] = [0, 0, 0]


@app.get("/table")
async def get_table():
    return table


@app.post("/table")
async def update_table(response: Table):
    global table
    table = response.table
    return {"message": "Table updated successfully"}


class PasswordJSON(BaseModel):
    password: str


@app.post("/wifi")
async def get_wifi_credentials(password_json: PasswordJSON):
    password = password_json.password
    print(f"Received password: {password}")
    if password == "micropython":
        return FileResponse("wifi_credentials.txt", media_type="text/plain")
    else:
        # return not even a 401, just return an empty response
        return ""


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
        messages.pop(
            0
        )  # remove the oldest message if there are already 10 messages in the list

    # generate a random username with length of 6, based on id address. same ip address should have the same username, but different ip address should have different username

    ip = request.headers.get("X-Forwarded-For", request.client.host)
    random.seed(ip)
    username = "".join(random.choices("abcdefghijklmnopqrstuvwxyz0123456789", k=6))

    messages.append(
        ChatMessage(message=message[:100], timestamp=time(), username=username)
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=5566)
