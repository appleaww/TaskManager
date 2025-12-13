# main.py
from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def read_root():
    return {"message": "Hello!"}
@app.get("/hyu")
def hui():
    return {"message": "this is huy!"}
