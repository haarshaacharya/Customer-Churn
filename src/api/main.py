
from fastapi import FastAPI
from src.api.upload import router

app = FastAPI(
    title="SmartChurn API",
    description="Customer Churn Analytics Backend",
    version="1.0.0"
)

app.include_router(router)


@app.get("/")
def home():
    return {"message": "SmartChurn API is running"}
